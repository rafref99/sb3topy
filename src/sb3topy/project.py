"""
project.py

Contains a helper class for managing the project and output directory.
"""

import json
import logging
import os
import tempfile
from os import path

from .parser import sanitizer

__all__ = ('Project', 'Manifest', 'save_compatibility_report')

logger = logging.getLogger(__name__)


class Project:
    """Read project data and collect unique source assets in encounter order."""

    def __init__(self, project_json):
        self.json = project_json

    def _assets(self, kind):
        return dict.fromkeys(
            item["md5ext"]
            for target in self.json["targets"]
            for item in target[kind]
        )

    def get_costumes(self):
        return self._assets("costumes")

    def get_sounds(self):
        return self._assets("sounds")

    def is_sb3(self):
        """Check structure before opening any assets or compiling scripts."""
        if not isinstance(self.json, dict) or not isinstance(self.json.get("targets"), list):
            if isinstance(self.json, dict) and "objName" in self.json:
                logger.error("Save this Scratch 2 project with Scratch 3 before converting.")
            else:
                logger.error("Invalid project.json: expected a list of targets.")
            return False

        stages = 0
        for target in self.json["targets"]:
            if (not isinstance(target, dict) or not isinstance(target.get("name"), str)
                    or not isinstance(target.get("isStage"), bool)
                    or not isinstance(target.get("blocks"), dict)):
                logger.error("Invalid Scratch target.")
                return False
            stages += target["isStage"]
            for kind in ("costumes", "sounds"):
                items = target.get(kind)
                if not isinstance(items, list):
                    logger.error("Missing %s list in %s", kind, target["name"])
                    return False
                for item in items:
                    if not isinstance(item, dict) or not sanitizer.valid_md5ext(item.get("md5ext")):
                        logger.error("Invalid %s asset name in %s", kind, target["name"])
                        return False
        if stages != 1:
            logger.error("Expected one Scratch stage, found %s", stages)
            return False
        return True

    def __getitem__(self, key):
        return self.json[key]

    def get(self, key, default=None):
        """Return a project.json value, matching dict.get."""
        return self.json.get(key, default)


class Manifest:
    """
    Handles the output directory for a project.

    """

    def __init__(self, output_dir=None):
        # Create the manifest dicts
        self.sounds = {}
        self.costumes = {}

        # Save the output directory
        if output_dir:
            self._tempdir = None
            self.output_dir = output_dir

        # Get a temporary directory
        else:
            self._tempdir = tempfile.TemporaryDirectory()
            self.output_dir = self._tempdir.name
            logger.info("Created a temporary directory at '%s'",
                        self.output_dir)

        # Create the assets folder if one doesn't exist
        assets_dir = path.join(self.output_dir, "assets")
        os.makedirs(assets_dir, exist_ok=True)


def save_json(project: Project, manifest: Manifest, pretty=False):
    """Saves the project.json data in the output directory"""
    save_path = path.join(manifest.output_dir, "project.json")

    logger.info("Saving project.json to '%s'", save_path)

    with open(save_path, 'w', encoding='utf-8') as json_file:
        json.dump(project.json, json_file,
                  indent=4 if pretty else None)


def save_compatibility_report(report, manifest: Manifest):
    """Save the parser's machine-readable compatibility analysis."""
    save_path = path.join(manifest.output_dir, "compatibility-report.json")
    logger.info("Saving compatibility report to '%s'", save_path)

    with open(save_path, 'w', encoding='utf-8') as report_file:
        json.dump(report, report_file, indent=2)
        report_file.write('\n')
