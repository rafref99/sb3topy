"""Shared asset storage for archives, extracted folders and Scratch downloads."""

import hashlib
import logging
import shlex
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

logger = logging.getLogger(__name__)
CHUNK_SIZE = 128 * 1024


def cached(destination: Path, settings) -> bool:
    """Never reuse an interrupted or corrupted download when verification is enabled."""
    if settings.FRESHEN_ASSETS or not destination.is_file():
        return False
    if not settings.VERIFY_ASSETS:
        return True
    with destination.open("rb") as stream:
        return hashlib.file_digest(stream, "md5").hexdigest() == destination.stem


def store(destination: Path, chunks, settings):
    """Stream, verify and replace an asset only after receiving its entire contents."""
    checksum = hashlib.md5() if settings.VERIFY_ASSETS else None
    size = 0
    with NamedTemporaryFile(dir=destination.parent, delete_on_close=False) as output:
        for chunk in chunks:
            size += len(chunk)
            if size > settings.MAX_ASSET_BYTES:
                raise ValueError(f"{destination.name} exceeds MAX_ASSET_BYTES")
            if checksum is not None:
                checksum.update(chunk)
            output.write(chunk)
        if checksum is not None and checksum.hexdigest() != destination.stem:
            logger.error("Asset '%s' has the wrong MD5", destination.name)
            return None
        output.close()
        Path(output.name).replace(destination)
    return destination.name


def read_limited(chunks, limit):
    """Bound decompressed project data before asking the JSON decoder to parse it."""
    data = bytearray()
    for chunk in chunks:
        if len(data) + len(chunk) > limit:
            raise ValueError(f"Project JSON exceeds {limit} bytes")
        data.extend(chunk)
    return data


def run_converter(command, source, destination, timeout, postprocess=None, **options):
    """Keep the previous output intact until an external conversion succeeds."""
    destination = Path(destination)
    with TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp, destination.name)
        # Split the command template first. Insert each path into its argument
        # without adding shell quotes to compound options such as VLC's --sout.
        args = [arg.format(INPUT=source, OUTPUT=staged, **options) for arg in shlex.split(command)]
        try:
            subprocess.run(
                args, check=True, capture_output=True, text=True, timeout=timeout or None
            )
            if not staged.is_file() or not staged.stat().st_size:
                logger.error("Converter produced no output for %s", source)
                return False
            if postprocess:
                postprocess(staged)
            staged.replace(destination)
        except subprocess.CalledProcessError as exc:
            logger.error("Conversion failed for %s: %s", source, exc.stderr or exc)
            return False
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.error("Conversion failed for %s: %s", source, exc)
            return False
    return True
