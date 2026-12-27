"""Read a Scratch 3 archive or a directory containing project.json."""

import json
import logging
import zipfile
from pathlib import Path

from .. import config, project
from . import assets

__all__ = ["extract_project", "Extract", "ExtractDirectory"]
logger = logging.getLogger(__name__)


def extract_project(manifest: project.Manifest, project_path, extract_config=None):
    """Return a project, or None for an unreadable or malformed source."""
    source = Path(project_path)
    logger.info("Extracting project from '%s'", source)
    try:
        if source.is_dir():
            return ExtractDirectory(manifest, source, extract_config).project
        with zipfile.ZipFile(source) as archive:
            return Extract(manifest, archive, extract_config).project
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, RecursionError) as exc:
        logger.error("Cannot read project '%s': %s", source, exc)
        return None


class Extract:
    """Both supported sources provide a binary stream for each named entry."""

    def __init__(self, manifest, project_zip, extract_config=None):
        self.config = extract_config or config.snapshot_config()
        self.output_dir = manifest.output_dir
        self.project_zip = project_zip
        self.project = project.Project(self.extract_json())
        if not self.project.is_sb3():
            self.project = None
            return
        for items, names in ((manifest.costumes, self.project.get_costumes()),
                             (manifest.sounds, self.project.get_sounds())):
            for name in names:
                items[name] = self.extract_asset(name)

    def _open(self, name):
        if self.project_zip.getinfo(name).flag_bits & 1:
            raise ValueError(f"Encrypted archive member: {name}")
        return self.project_zip.open(name)

    def extract_json(self):
        with self._open("project.json") as stream:
            chunks = iter(lambda: stream.read(assets.CHUNK_SIZE), b"")
            return json.loads(assets.read_limited(chunks, self.config.MAX_PROJECT_BYTES))

    def extract_asset(self, md5ext):
        destination = Path(self.output_dir, "assets", md5ext)
        if assets.cached(destination, self.config):
            return md5ext
        try:
            with self._open(md5ext) as stream:
                chunks = iter(lambda: stream.read(assets.CHUNK_SIZE), b"")
                return assets.store(destination, chunks, self.config)
        except (KeyError, FileNotFoundError, ValueError, zipfile.BadZipFile) as exc:
            logger.warning("Cannot extract asset '%s': %s", md5ext, exc)
            return None


class ExtractDirectory(Extract):
    def __init__(self, manifest, project_dir, extract_config=None):
        self.project_dir = Path(project_dir)
        super().__init__(manifest, None, extract_config)

    def _open(self, name):
        return (self.project_dir / name).open("rb")
