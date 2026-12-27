"""Download Scratch projects, verifying their JSON and assets when requested."""

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

try:
    import requests
except ImportError:
    requests = None

from .. import config, project
from . import assets

__all__ = ["download_project", "Download", "project_id_from_url"]
logger = logging.getLogger(__name__)


def project_id_from_url(value):
    """Accept an ID or a Scratch project link, including the editor URL."""
    match = re.fullmatch(
        r"(?:(?:https?://)?(?:www\.)?scratch\.mit\.edu/projects/)?"
        r"([0-9]+)(?:/(?:editor|fullscreen|embed))?/?(?:[?#].*)?",
        str(value).strip(), re.IGNORECASE,
    )
    return match[1] if match else None


def download_project(manifest: project.Manifest, project_url, download_config=None):
    project_id = project_id_from_url(project_url)
    if project_id is None:
        logger.error("Invalid Scratch project URL or ID")
        return None
    logger.info("Downloading Scratch project %s", project_id)
    return Download(manifest, project_id, download_config=download_config).project


class Download:
    def __init__(self, manifest, project_id, output_dir=None, download_config=None):
        self.config = download_config or config.snapshot_config()
        self.output_dir = manifest.output_dir
        self.project_id = project_id
        self.project = None
        if requests is None:
            logger.error("Downloading projects requires requests.")
            return

        metadata = self.project_metadata()
        if not isinstance(metadata, dict) or not metadata.get("project_token"):
            logger.error("Could not retrieve project %s. Is it shared?", project_id)
            return
        project_json = self.download_json(metadata["project_token"])
        if project_json is None:
            return
        sb3 = project.Project(project_json)
        if not sb3.is_sb3():
            return

        costumes, sounds = sb3.get_costumes(), sb3.get_sounds()
        names = list(dict.fromkeys([*costumes, *sounds]))
        if names:
            workers = min(len(names), max(1, int(self.config.DOWNLOAD_THREADS)))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = dict(pool.map(self.download_asset, names))
            manifest.costumes.update((name, results[name]) for name in costumes)
            manifest.sounds.update((name, results[name]) for name in sounds)
        self.project = sb3

    def _get_json(self, url, *, token=None):
        try:
            params = {"token": token} if token else None
            with requests.get(url, params=params, timeout=self.config.DOWNLOAD_TIMEOUT,
                              stream=True) as response:
                response.raise_for_status()
                raw = assets.read_limited(response.iter_content(assets.CHUNK_SIZE),
                                          self.config.MAX_PROJECT_BYTES)
            expected = self.config.JSON_SHA
            if token and expected:
                actual = sha256(raw).hexdigest()
                if expected in (True, 1, "1"):
                    logger.warning("SHA256 not provided for JSON: %s", actual)
                elif actual != expected:
                    logger.error("Project JSON SHA256 mismatch: %s", actual)
                    return None
            return json.loads(raw)
        except (requests.RequestException, ValueError, RecursionError) as exc:
            # Request exceptions may include the full token-bearing URL.
            logger.error("Cannot read JSON from %s (%s)", url, type(exc).__name__)
            return None

    def project_metadata(self):
        return self._get_json(f"{self.config.PROJECT_TOKEN_HOST}/{self.project_id}")

    def download_json(self, token):
        return self._get_json(f"{self.config.PROJECT_HOST}/{self.project_id}", token=token)

    def download_asset(self, md5ext):
        destination = Path(self.output_dir, "assets", md5ext)
        if assets.cached(destination, self.config):
            return md5ext, md5ext
        url = f"{self.config.ASSET_HOST}/internalapi/asset/{md5ext}/get/"
        try:
            with requests.get(url, timeout=self.config.DOWNLOAD_TIMEOUT, stream=True) as response:
                response.raise_for_status()
                chunks = response.iter_content(assets.CHUNK_SIZE)
                return md5ext, assets.store(destination, chunks, self.config)
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Cannot download asset '%s': %s", md5ext, exc)
            return md5ext, None
