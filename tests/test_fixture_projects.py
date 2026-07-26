import json
import tempfile
import unittest
from pathlib import Path

from sb3topy import config, main


FIXTURES = Path(__file__).with_name("fixtures")


class FixtureProjectTests(unittest.TestCase):
    def convert_fixture(self, name, output_dir):
        values = config.snapshot_config().to_dict()
        values.update({
            "PROJECT_PATH": str(FIXTURES / f"{name}.sb3"),
            "PROJECT_URL": None,
            "OUTPUT_PATH": str(output_dir),
            "AUTORUN": False,
            "CONVERT_ASSETS": False,
            "COPY_ENGINE": False,
            "PARSE_PROJECT": True,
            "DEBUG_JSON": False,
        })
        result = main.run(config.ConfigSnapshot(values))
        self.assertTrue(result)

        project_path = output_dir / "project.py"
        code = project_path.read_text(encoding="utf-8")
        compile(code, project_path, "exec")
        report = json.loads(
            (output_dir / "compatibility-report.json").read_text(encoding="utf-8")
        )
        return code, report

    def test_variables_and_lists_fixture(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            code, report = self.convert_fixture(
                "variables_lists", Path(temp_dir, "output")
            )

        self.assertIn("self.var_score = 10", code)
        self.assertIn("self.list_items.append('ready')", code)
        self.assertEqual(report["unsupported_blocks"], [])

    def test_broadcast_fixture(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            code, report = self.convert_fixture("broadcasts", Path(temp_dir, "output"))

        self.assertIn("util.send_broadcast('message')", code)
        self.assertIn("@on_broadcast('message')", code)
        self.assertEqual(report["unsupported_blocks"], [])

    def test_clone_fixture(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            code, report = self.convert_fixture("clones", Path(temp_dir, "output"))

        self.assertIn("self.create_clone_of(util, '_myself_')", code)
        self.assertIn("@on_clone_start", code)
        self.assertEqual(report["unsupported_blocks"], [])

    def test_unsupported_fixture_is_reported(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            _code, report = self.convert_fixture("unsupported", Path(temp_dir, "output"))

        unsupported = {
            item["opcode"]: item for item in report["unsupported_blocks"]
        }
        self.assertIn("looks_say", unsupported)
        self.assertIn("example_extension_do_thing", unsupported)


if __name__ == "__main__":
    unittest.main()
