import json
import tempfile
import unittest
from pathlib import Path

from sb3topy import config, project as project_helpers
from sb3topy.parser import linter
from sb3topy.parser import parser as project_parser


def make_stage(blocks=None):
    """Return the minimum Stage structure needed by the converter."""
    return {
        "isStage": True,
        "name": "Stage",
        "variables": {},
        "lists": {},
        "broadcasts": {},
        "blocks": blocks or {},
        "comments": {},
        "currentCostume": 0,
        "costumes": [],
        "sounds": [],
        "volume": 100,
        "layerOrder": 0,
        "tempo": 60,
        "videoTransparency": 50,
        "videoState": "off",
        "textToSpeechLanguage": None,
    }


class LinterTests(unittest.TestCase):
    def test_unsupported_blocks_are_aggregated_by_opcode(self):
        project_data = {
            "targets": [make_stage({
                "say-one": {"opcode": "looks_say"},
                "say-two": {"opcode": "looks_say"},
                "extension": {"opcode": "example_extension_do_thing"},
                "ask": {"opcode": "sensing_askandwait"},
            })],
            "extensions": ["example_extension"],
        }

        report = linter.lint_project(project_data)

        unsupported = {
            item["opcode"]: item for item in report["unsupported_blocks"]
        }
        self.assertEqual(unsupported["looks_say"]["count"], 2)
        self.assertEqual(unsupported["looks_say"]["targets"], ["Stage"])
        self.assertIn("example_extension_do_thing", unsupported)
        self.assertEqual(
            report["limited_blocks"][0]["opcode"],
            "sensing_askandwait",
        )

    def test_parser_writes_compatibility_report(self):
        project_data = {
            "targets": [make_stage()],
            "extensions": [],
            "monitors": [],
        }

        with tempfile.TemporaryDirectory() as output_dir:
            manifest = project_helpers.Manifest(output_dir)
            project_parser.parse_project(
                project_helpers.Project(project_data),
                manifest,
                config.snapshot_config(),
            )

            report_path = Path(output_dir, "compatibility-report.json")
            report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(report["stats"]["targets"], 1)
        self.assertEqual(report["unsupported_blocks"], [])
        self.assertEqual(
            report["assets"],
            {"missing_costumes": [], "missing_sounds": []},
        )

    def test_only_loudness_greater_than_events_are_limited(self):
        project_data = {
            "targets": [make_stage({
                "timer": {
                    "opcode": "event_whengreaterthan",
                    "fields": {"WHENGREATERTHANMENU": ["TIMER", None]},
                },
                "loudness": {
                    "opcode": "event_whengreaterthan",
                    "fields": {"WHENGREATERTHANMENU": ["LOUDNESS", None]},
                },
            })],
        }

        report = linter.lint_project(project_data)

        self.assertEqual(len(report["limited_blocks"]), 1)
        self.assertEqual(report["limited_blocks"][0]["count"], 1)
        self.assertEqual(
            report["limited_blocks"][0]["opcode"],
            "event_whengreaterthan",
        )


if __name__ == "__main__":
    unittest.main()
