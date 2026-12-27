"""
linter.py

Provides pre-conversion analysis for Scratch projects.
"""

from collections import Counter, defaultdict
from typing import Any, Dict

from .specmap import data


NO_OP_BLOCKS = {
    "looks_sayforsecs": "speech bubbles are not implemented",
    "looks_say": "speech bubbles are not implemented",
    "looks_thinkforsecs": "thought bubbles are not implemented",
    "looks_think": "thought bubbles are not implemented",
}

LIMITED_BLOCKS = {
    "sensing_askandwait": "uses blocking console input instead of an on-stage prompt",
    "sensing_loudness": "microphone input is not implemented and reports zero",
    "sensing_setdragmode": "drag mode is stored, but sprite dragging is not implemented",
}

LOUDNESS_EVENT_REASON = "microphone input is not implemented, so loudness events do not run"


class Linter:
    """
    Analyzes a Scratch project to identify potential issues and provide statistics.
    """

    def __init__(self, project_json: Dict[str, Any]):
        self.project_json = project_json
        self.results = {
            "stats": {
                "targets": 0,
                "blocks": 0,
                "variables": 0,
                "lists": 0,
                "costumes": 0,
                "sounds": 0
            },
            "warnings": [],
            "extensions": [],
            "unsupported_blocks": [],
            "limited_blocks": [],
        }
        self._opcode_counts = Counter()
        self._opcode_targets = defaultdict(set)
        self._limited_counts = Counter()
        self._limited_targets = defaultdict(set)
        self._limited_reasons = {}

    def analyze(self) -> Dict[str, Any]:
        """Runs the full analysis and returns the results."""
        if 'targets' not in self.project_json:
            return self.results

        self.results["extensions"] = self.project_json.get('extensions', [])

        for target in self.project_json['targets']:
            self._analyze_target(target)

        self._summarize_blocks()
        self._check_project_wide()

        return self.results

    def _analyze_target(self, target: Dict[str, Any]):
        """Analyzes a single target (Sprite or Stage)."""
        self.results["stats"]["targets"] += 1
        self.results["stats"]["variables"] += len(target.get('variables', {}))
        self.results["stats"]["lists"] += len(target.get('lists', {}))
        self.results["stats"]["costumes"] += len(target.get('costumes', []))
        self.results["stats"]["sounds"] += len(target.get('sounds', []))

        blocks = target.get('blocks', {})
        self.results["stats"]["blocks"] += len(blocks)

        for block_id, block in blocks.items():
            if not isinstance(block, dict):
                continue
            self._analyze_block(block, target['name'])

    def _analyze_block(self, block: Dict[str, Any], target_name: str):
        """Analyzes a single block for potential issues."""
        opcode = block.get('opcode', '')
        # Scratch encodes dropdown choices as shadow blocks. Their single
        # field is read by parse_input, not dispatched as an opcode.
        if opcode == "procedures_prototype":
            return  # registered separately during the first parser pass
        if block.get("shadow") and len(block.get("fields", {})) == 1:
            return
        if opcode:
            self._opcode_counts[opcode] += 1
            self._opcode_targets[opcode].add(target_name)

        limited_reason = LIMITED_BLOCKS.get(opcode)
        if opcode == "event_whengreaterthan":
            menu = block.get("fields", {}).get("WHENGREATERTHANMENU", [""])[0]
            if str(menu).lower() == "loudness":
                limited_reason = LOUDNESS_EVENT_REASON
        if limited_reason is not None:
            self._limited_counts[opcode] += 1
            self._limited_targets[opcode].add(target_name)
            self._limited_reasons[opcode] = limited_reason

    def _summarize_blocks(self):
        """Aggregate unsupported and limited opcodes into useful warnings."""
        for opcode in sorted(self._opcode_counts):
            count = self._opcode_counts[opcode]
            targets = sorted(self._opcode_targets[opcode])

            if opcode in NO_OP_BLOCKS:
                reason = NO_OP_BLOCKS[opcode]
            elif opcode not in data.BLOCKS:
                reason = "no conversion mapping is available"
            else:
                reason = None

            if reason is not None:
                item = {
                    "opcode": opcode,
                    "count": count,
                    "targets": targets,
                    "reason": reason,
                }
                self.results["unsupported_blocks"].append(item)
                self.results["warnings"].append({
                    "type": "unsupported_block",
                    "opcode": opcode,
                    "message": (
                        f"Unsupported block '{opcode}' occurs {count} time(s) "
                        f"in {', '.join(targets)}: {reason}."
                    ),
                })
                continue

            if opcode in self._limited_counts:
                reason = self._limited_reasons[opcode]
                item = {
                    "opcode": opcode,
                    "count": self._limited_counts[opcode],
                    "targets": sorted(self._limited_targets[opcode]),
                    "reason": reason,
                }
                self.results["limited_blocks"].append(item)
                self.results["warnings"].append({
                    "type": "limited_block",
                    "opcode": opcode,
                    "message": (
                        f"Limited block '{opcode}' occurs {item['count']} time(s) "
                        f"in {', '.join(item['targets'])}: {reason}."
                    ),
                })

    def _check_project_wide(self):
        """Checks for project-wide issues."""
        if self.results["stats"]["blocks"] > 5000:
            self.results["warnings"].append({
                "type": "performance",
                "message": "Project has a large number of blocks (>5000), which may impact conversion time and performance."
            })

        for ext in self.results["extensions"]:
            if ext not in ('pen',):  # List known well-supported extensions
                self.results["warnings"].append({
                    "type": "extension",
                    "message": f"Project uses extension '{ext}' which may not be fully supported."
                })

def lint_project(project_json: Dict[str, Any]) -> Dict[str, Any]:
    """Helper function to lint a project."""
    linter = Linter(project_json)
    return linter.analyze()
