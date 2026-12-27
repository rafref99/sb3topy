"""
codemap.py

Used to store and generate code snippets
"""

import logging
import re
from textwrap import indent, indent as indent_text
from typing import Any, Dict, List, Optional

from .. import sanitizer, targets

logger = logging.getLogger(__name__)


REPORTER_MONITORS = {
    "motion_xposition": ("x position", "xpos"),
    "motion_yposition": ("y position", "ypos"),
    "motion_direction": ("direction", "direction"),
    "sensing_timer": ("timer", "timer"),
    "sound_volume": ("volume", "volume"),
}


def create_header(target: targets.Target) -> str:
    """Creates code between "class ...:" and "def __init__" """

    return repr(f"Sprite {target['name']}")


def file_header() -> str:
    """Primarily contain imports for the file"""
    return (
        "import math\n"
        "import time\n\n"
        "import engine\n"
        "from engine.events import *\n"
        "from engine.monitors import Monitor, ListMonitor, ReporterMonitor\n"
        "from engine.operators import *\n"
        "from engine.types import *"
    )


def file_footer(monitors_code="") -> str:
    """Creates the code at the end to run the program"""
    # Create an if __name__ == '__main__' statement
    if monitors_code:
        monitors_code = (
            "def setup_monitors(SPRITES):\n"
            f"{indent_text(monitors_code, '    ')}\n"
        )
        setup_arg = "setup_monitors"
    else:
        setup_arg = ""

    return (
        "{monitors_code}\n\n"
        "if __name__ == '__main__':\n"
        "    engine.start_program({setup_arg})"
    ).format(monitors_code=monitors_code, setup_arg=setup_arg)


def create_init(target: targets.Target, manifest: Any) -> str:
    """Creates Python __init__ code for a target dict"""
    info = (
        "self._xpos = {xpos}\n"
        "self._ypos = {ypos}\n"
        "self._direction = {direction}\n"
        "self.draggable = {draggable}\n"
        "self.tempo = {tempo}\n"
        "self.videoState = {video_state}\n"
        "self.videoTransparency = {video_transparency}\n"
        "self.textToSpeechLanguage = {tts_language}\n"
        "self.shown = {visible}\n"
        "self.pen = Pen(self)"
    ).format(
        xpos=sanitizer.numeric_literal(target.get('x'), 0),
        ypos=sanitizer.numeric_literal(target.get('y'), 0),
        direction=sanitizer.numeric_literal(target.get('direction'), 90),
        draggable=bool(target.get('draggable', False)),
        tempo=sanitizer.numeric_literal(target.get('tempo'), 60),
        video_state=sanitizer.quote_string(target.get('videoState', 'off')),
        video_transparency=sanitizer.numeric_literal(target.get('videoTransparency'), 50),
        tts_language=("None" if target.get('textToSpeechLanguage') is None
                      else sanitizer.quote_string(target.get('textToSpeechLanguage'))),
        visible=bool(target.get('visible', True))
    ) + "\n\n"

    costumes = parse_costumes(target, manifest.costumes) + "\n\n"
    sounds = parse_sounds(target, manifest.sounds) + "\n\n"

    vars_init = parse_variables(target) + "\n\n"
    lists_init = parse_lists(target) + "\n"

    init_code = info + costumes + sounds + vars_init + lists_init

    return (
        "def __init__(self, parent=None):\n"
        "    super().__init__(parent)\n"
        "    if parent is not None:\n"
        "        return\n\n"
        "{init_code}\n"
        "    self.sprite.layer = {layer}"
    ).format(
        init_code=indent(init_code, "    "),
        layer=int(target['layerOrder'])
    )


def target_class(code: str, name: str, clean_name: str) -> str:
    """Creates the class code for a Target"""
    return (
        "@sprite({name})\n"
        "class {ident}(Target):\n"
        "{code}"
    ).format(
        code=indent(code, "    "),
        name=sanitizer.quote_field(name),
        ident=clean_name
    )


def parse_costumes(target: targets.Target, assets: Dict[str, str]) -> str:
    """Creates code to init costumes for a target"""
    costumes = []

    # Create a dict str for each costume
    for costume in target['costumes']:
        name = sanitizer.quote_string(costume['name'])

        md5ext = assets.get(costume["md5ext"])

        # Get the bitmap scale for converted svgs
        if md5ext and "-svg" in md5ext:
            scale = int(re.search(r"-svg-(\d+)x", md5ext)[1])
            center_scale = scale
        else:
            scale = int(costume.get('bitmapResolution', 2)) or 1
            center_scale = 1

        # Create the costume dict
        costumes.append((
            "{{\n"
            "    'name': {name},\n"
            "    'path': {path},\n"
            "    'center': {center},\n"
            "    'scale': {scale}\n"
            "}}"
        ).format(
            name=name,
            path=repr(md5ext),
            center=(
                int(costume.get('rotationCenterX', 0) * center_scale),
                int(costume.get('rotationCenterY', 0) * center_scale)
            ),
            scale=scale
        ))

    # Create the costumes list string
    costumes = "[\n" + \
        indent(',\n'.join(costumes), "    ") + "\n]"

    return (
        "self.costume = Costumes(\n"
        "   {costume}, {size}, {rotation}, {costumes})"
    ).format(
        costume=int(target['currentCostume']),
        size=sanitizer.numeric_literal(target.get('size'), 100),
        rotation=sanitizer.quote_string(target.get('rotationStyle')),
        costumes=costumes
    )


def parse_sounds(target: targets.Target, assets: Dict[str, str]) -> str:
    """Creates code to init sounds for a target"""
    sounds = []

    # Create a dict string for each sound
    for sound in target['sounds']:
        name = sanitizer.quote_string(sound['name'])

        # Get the validated and modified md5ext from assets
        md5ext = assets.get(sound["md5ext"])

        sounds.append((
            "{{\n"
            "    'name': {name},\n"
            "    'path': {path}\n"
            "}}"
        ).format(
            name=name,
            path=repr(md5ext)
        ))

    # Create the sounds list string
    sounds = "[\n" + indent(',\n'.join(sounds), "    ") + "\n]"

    return (
        "self.sounds = Sounds(\n"
        "    {volume}, {sounds})"
    ).format(
        volume=int(target['volume']),
        sounds=sounds
    )


def parse_variables(target: targets.Target) -> str:
    """Creates code to init variables for a target and clones"""
    vars_init = []
    emitted = set()

    for varid, value in target['variables'].items():
        # Get the variable instance using ID if available
        var = target.vars.get_var('var', varid)

        # Get the clean name
        name = var.clean_name
        emitted.add(name)

        # Cast the value
        type_ = var.get_type()
        if type_ == 'any':
            value = sanitizer.quote_number(value[1])
        else:
            value = sanitizer.cast_literal(value[1], type_)

        vars_init.append(f"self.{name} = {value}")

    for var in target.vars.local_vars.dict.values():
        name = var.clean_name
        if name in emitted or not name.startswith('var_'):
            continue
        vars_init.append(f"self.{name} = 0")
        emitted.add(name)

    return '\n'.join(vars_init).rstrip()


def parse_lists(target: targets.Target) -> str:
    """Creates code to init lists for a target and clones"""
    list_init = []

    # Used for duplicate detection
    lists = {}

    for lstid, lst in target['lists'].items():
        # Hack for duplicate lists
        if lst[0] in lists and lists[lst[0]] and not lst[1]:
            continue
        lists[lst[0]] = lst[1]

        # Validate list items
        items = []
        for value in lst[1]:
            items.append(sanitizer.quote_number(value))

        # Get the list Variable object using ID
        var = target.vars.get_var('list', lstid)
        list_class = var.get_list_type()
        logger.debug("Treating list '%s' as %s", var.clean_name, list_class)

        # Create code to initialize the list
        list_init.append((
            "self.{name} = {class_}(\n"
            "{items}\n"
            ")"
        ).format(
            name=var.clean_name,
            items=indent("[" + ', '.join(items) + "]", "    "),
            class_=list_class
        ))

    return "\n".join(list_init).rstrip()


def parse_monitors(monitors: List[Dict[str, Any]], targets: targets.Targets) -> str:
    """Creates code to initialize variable and list monitors"""
    monitor_init = []

    for monitor in monitors:
        # Get the target name
        target_name = monitor.get('spriteName') or monitor.get('target') or 'Stage'
        if not target_name:
            target_name = 'Stage'

        target = targets.get(target_name)
        if not target:
            continue

        clean_target = "SPRITES.stage" if target_name == 'Stage' else f"SPRITES[{sanitizer.quote_string(target_name)}]"
        
        if monitor['mode'] == 'list':
            if 'LIST' not in monitor['params']:
                logger.warning("Skipping unsupported list monitor '%s'",
                               monitor.get('id'))
                continue

            # List monitor
            var = target.vars.get_var('list', monitor['params']['LIST'])
            monitor_init.append((
                "SPRITES.monitors.append(ListMonitor(\n"
                "    {name}, {target}, {varname},\n"
                "    {x}, {y}, {width}, {height}, {visible}\n"
                "))"
            ).format(
                name=sanitizer.quote_string(target.vars.local_ids.get(monitor['params']['LIST'], monitor['params']['LIST'])),
                target=clean_target,
                varname=sanitizer.quote_string(var.clean_name),
                x=sanitizer.numeric_literal(monitor['x']),
                y=sanitizer.numeric_literal(monitor['y']),
                width=sanitizer.numeric_literal(monitor['width']),
                height=sanitizer.numeric_literal(monitor['height']),
                visible=bool(monitor['visible'])
            ))
        elif 'VARIABLE' in monitor['params']:
            # Variable monitor
            var = target.vars.get_var('var', monitor['params']['VARIABLE'])
            monitor_init.append((
                "SPRITES.monitors.append(Monitor(\n"
                "    {name}, {target}, {varname},\n"
                "    {x}, {y}, {visible}, {mode}, {slider_min}, {slider_max}\n"
                "))"
            ).format(
                name=sanitizer.quote_string(target.vars.local_ids.get(monitor['params']['VARIABLE'], monitor['params']['VARIABLE'])),
                target=clean_target,
                varname=sanitizer.quote_string(var.clean_name),
                x=sanitizer.numeric_literal(monitor['x']),
                y=sanitizer.numeric_literal(monitor['y']),
                visible=bool(monitor['visible']),
                mode=sanitizer.quote_string(monitor['mode']),
                slider_min=sanitizer.numeric_literal(monitor.get('sliderMin')),
                slider_max=sanitizer.numeric_literal(monitor.get('sliderMax'), 100),
            ))
        elif monitor.get('opcode') in REPORTER_MONITORS:
            reporter_name, reporter_attr = REPORTER_MONITORS[monitor['opcode']]
            monitor_init.append((
                "SPRITES.monitors.append(ReporterMonitor(\n"
                "    {name}, {target}, {reporter},\n"
                "    {x}, {y}, {visible}, {mode}\n"
                "))"
            ).format(
                name=sanitizer.quote_string(reporter_name),
                target=clean_target,
                reporter=sanitizer.quote_string(reporter_attr),
                x=sanitizer.numeric_literal(monitor['x']),
                y=sanitizer.numeric_literal(monitor['y']),
                visible=bool(monitor['visible']),
                mode=sanitizer.quote_string(monitor.get('mode', 'default')),
            ))
        else:
            logger.warning("Skipping unsupported monitor '%s' with opcode '%s'",
                           monitor.get('id'), monitor.get('opcode'))

    return "\n".join(monitor_init)


def yield_() -> str:
    """Returns the code for a yield"""
    return "await self.yield_()"
