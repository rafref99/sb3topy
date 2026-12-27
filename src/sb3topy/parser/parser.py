"""
parser.py

Orchestrates the job of parsing the project.json
"""

import logging
from typing import Dict, Any, Optional, Tuple

from .. import config, project as project_helpers
from . import sanitizer, specmap, targets, linter
from .specmap import codemap
from .variables import Variables

__all__ = ('parse_project', 'Parser')

logger = logging.getLogger(__name__)


def parse_project(project, manifest, parser_config=None):
    """Parses project and returns the Python code"""
    logger.info("Compiling project into Python...")
    Variables.reset()
    targets.Target.broadcasts = {}
    targets.Target.cloned_targets = set()
    return Parser(project, manifest, parser_config).parse()


class Parser:
    """
    Handles parsing a target

    Attributes:
        targets: A Targets instance used to handle each target in the
            sb3 project.json.

        project: A dict like object containing the data from the sb3
            project.json.
    """

    def __init__(self, project, manifest, parser_config=None):
        self.config = parser_config or config.snapshot_config()
        self.targets = targets.Targets(self.config)
        self.manifest = manifest
        self.project = project
        self._active_blocks = set()

    def parse(self):
        """Parses the sb3 and returns Python code"""
        # Run pre-conversion analysis
        results = linter.lint_project(self.project.json)
        for warning in results['warnings']:
            logger.warning("Linter: %s", warning['message'])
        results["assets"] = {
            "missing_costumes": sorted(
                name for name, converted in self.manifest.costumes.items()
                if converted is None
            ),
            "missing_sounds": sorted(
                name for name, converted in self.manifest.sounds.items()
                if converted is None
            ),
        }

        fallback = sorted(name for name, converted in self.manifest.costumes.items()
                          if converted and converted.endswith("-fallback.png"))
        if fallback:
            results["assets"]["fallback_costumes"] = fallback

        # Run the first parsing pass
        self.first_pass()

        # Run the second parsing pass
        self.second_pass()

        # Validate once in context. Re-parsing every nested expression and
        # statement separately was expensive and could miss invalid modules.
        code = self.third_pass()
        compile(code, "project.py", "exec", dont_inherit=True)
        project_helpers.save_compatibility_report(results, self.manifest)
        return code

    def first_pass(self):
        """
        Runs the first pass of the parser.
        The first pass creates classes for targets and prototypes,
        and marks universal variable used in sensing_of.
        """
        logger.info("Initializing parser...")

        # Create a class for each target
        self.targets.add_targets(self.project['targets'])

        # Have each target run a first pass
        for target in self.targets:
            target.first_pass()

    def second_pass(self):
        """
        Runs the second pass of the parser.

        Creates classes for each Variable and runs type
        guessing for variables and procedure arguments.

        Also names solo broadcast receivers.
        """
        logger.info("Running optimizations...")

        for target in self.targets:
            target.second_pass()

        # Guess the type of each variable
        if self.config.VAR_TYPES:
            self.targets.digraph.resolve()

        # Name solo broadcast receivers
        broadcasts = targets.Target.broadcasts
        for broadcast, target_name in broadcasts.items():
            if target_name is not None:
                target = self.targets.targets[target_name]
                target.events.name_hat("broadcast_{BROADCAST}", {
                    'BROADCAST': broadcast})

    def third_pass(self):
        """
        Runs the third pass of the parser.
        This pass actually creates the Python code for the project.
        """
        logger.info("Generating Python code...")

        sections = [codemap.file_header()]

        for target in self.targets:
            self.target = target
            sections.append(self.parse_target(target))

        # Parse monitors
        monitors_code = codemap.parse_monitors(
            self.project.get('monitors', []), self.targets)

        sections.append(codemap.file_footer(monitors_code))
        return "\n\n\n".join(sections) + "\n"

    def parse_target(self, target: targets.Target):
        """Converts a sb3 target dict into the code for a Python class"""

        # Get property definitions, class description, etc.
        header_code = codemap.create_header(target) + "\n\n"

        # Parse variables, lists, costumes, and sounds
        init_code = codemap.create_init(target, self.manifest) + "\n\n"

        # Parse all blocks into code
        block_code = self.parse_blocks()

        # Indent init and block code
        code = header_code + init_code + block_code

        # Return the final code for the class
        return codemap.target_class(code, target['name'], target.clean_name)

    def parse_blocks(self):
        """Creates a function for each topLevel hat in self.target.blocks"""
        # Parse all topLevel blocks into code
        code = []
        for blockid, block in self.target.hats:
            code.append(self.parse_hat(blockid, block))

        return '\n\n'.join(code)

    def parse_hat(self, blockid, block):
        """Gets the code if any, for a topLevel block"""

        # Verify the block is a known hat
        if specmap.is_hat(block):
            try:
                return self.parse_stack(blockid)[1]
            finally:
                # A procedure with no body never enters a nested parse_stack.
                self.target.prototype = None

        logger.debug("Skipping topLevel block '%s' with opcode '%s'",
                     blockid, block['opcode'])
        return ""

    def parse_stack(self, blockid: str, parent_block: Optional[Dict[str, Any]] = None) -> Tuple[str, str]:
        """Emit a chain of blocks without modifying the source project."""
        statements = []
        chain = []
        return_type = "stack"
        try:
            while blockid is not None:
                if blockid in self._active_blocks:
                    raise ValueError(f"Cyclic block reference in {self.target['name']}: {blockid}")
                self._active_blocks.add(blockid)
                chain.append(blockid)
                source = self.target.blocks[blockid]
                # Hat and custom-block mutations rewrite fields, inputs and next.
                block = dict(source, fields=source["fields"].copy(), inputs=source["inputs"].copy())
                blockmap = specmap.get_blockmap(block, self.target)
                args = {name: ("field", field) for name, field in block["fields"].items()}
                args.update({
                    name: specmap.parse_input(self.target.blocks, value)
                    for name, value in block["inputs"].items()
                })
                parsed = {
                    name: self.parse_arg(name, args, end_type, block)
                    for name, end_type in blockmap.args.items()
                }
                statements.append(blockmap.format_code(parsed))
                return_type = blockmap.return_type
                blockid = block["next"]
        finally:
            self._active_blocks.difference_update(chain)

        if (parent_block and specmap.is_loop(parent_block) and return_type == "stack"):
            statements.append(codemap.yield_())

        return return_type, "\n".join(statements).strip()

    def parse_arg(self, name, args, end_type, block):
        """Return source for an input, preserving the original grouping."""
        # Get the unparsed value and type from args
        start_type, value = args.get(name, ('none', "None"))

        # A forever/repeat-until block with an empty body must still yield.
        if start_type == "none" and end_type == "stack" and specmap.is_loop(block):
            return codemap.yield_()

        # An unparsed block
        if start_type == 'blockid':
            start_type, value = self.parse_stack(value, block)

        # A variable reporter
        elif start_type == 'variable':
            # Identify variable by its name
            # If the variable exists, get its type and reference
            start_type = self.target.vars.get_type('var', value)
            value = self.target.vars.get_reference('var', value)

        # A list reporter
        elif start_type == 'list_reporter':
            start_type = 'block'
            value = self.target.vars.get_reference('list', value) + '.join()'

        # Directly cast a literal
        if start_type == 'literal':
            if end_type == 'field':
                value = self.parse_field(value, end_type, args)
            else:
                value = sanitizer.cast_literal(value, end_type)
        elif start_type == 'field':
            # Fields take special parsing
            value = self.parse_field(value, end_type, args)
        else:
            # Put a runtime cast wrapper around a block
            value = sanitizer.cast_wrapper(value, start_type, end_type)

        return value

    def parse_field(self, value, end_type, args):
        """
        Parses a field depending on the value of end_type.

        If end_type is 'field', the value will be lowered and quoted.

        If end_type is 'variable', the value will
        be converted into a variable identifier.

        If end_type is 'list', the value will
        be converted into a list identifier.

        If end_type is 'property', the value will
        be converted into a universal identifier.

        If end_type is 'hat_ident', the value will
        be converted into a function identifier.

        Otherwise, the value will be quoted and a warning shown.
        """
        # Resolve the variable/list name if it's an ID
        if end_type in ('variable', 'list', 'variable_name', 'list_name'):
            # The value could be [name, id] or just name/id
            if isinstance(value, (list, tuple)):
                value = value[1] if len(value) > 1 else value[0]
        elif isinstance(value, (list, tuple)):
            value = value[0]

        # Quote and lower a field
        if end_type == 'field':
            return sanitizer.quote_field(value.lower())

        # Get a variable identifier
        if end_type == 'variable':
            return self.target.vars.get_reference('var', value)

        # Get a list identifier
        if end_type == 'list':
            return self.target.vars.get_reference('list', value)

        # Get the generated attribute name used by a variable monitor
        if end_type == 'variable_name':
            variable = self.target.vars.get_var('var', value)
            return sanitizer.quote_string(variable.clean_name)

        # Get the generated attribute name used by a list monitor
        if end_type == 'list_name':
            variable = self.target.vars.get_var('list', value)
            return sanitizer.quote_string(variable.clean_name)

        # Get a universal variable identifier
        if end_type == 'property':
            return Variables.get_universal(value)

        # Create a hat identifier
        if end_type == 'hat_ident':
            return self.target.events.name_hat(
                value, {name: val[1] for name, val in args.items()})

        # Get an existing hat identifier for another target
        if end_type == 'ex_hat_ident':
            target_name = args['TARGET'][1]
            if isinstance(target_name, (list, tuple)):
                target_name = target_name[0]
            return self.targets.targets[
                target_name].events.existing_hat(
                    value, {
                        name: val[1][0] if isinstance(val[1], (list, tuple)) else val[1]
                        for name, val in args.items()
                    })

        # Get a procedure argument identifier
        if end_type == 'proc_arg':
            return self.target.prototype.get_arg(value)

        # Default to quoting
        logger.warning("Unknown field type '%s'", end_type)
        return sanitizer.quote_field(value)
