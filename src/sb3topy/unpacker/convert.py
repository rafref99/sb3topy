"""Convert SVG costumes and, optionally, MP3 sounds to runtime assets."""

import logging
import shlex
import shutil
from concurrent.futures import ThreadPoolExecutor
from os import path

from .. import config, project
from . import assets, convert_svg

__all__ = ('convert_assets', 'Convert')

logger = logging.getLogger(__name__)


def convert_assets(manifest: project.Manifest, convert_config=None):
    """
    Converts all assets in project to a supported format
    """
    logger.info("Converting project assets...")
    Convert(manifest, convert_config)


class Convert:
    """Converts all assets in project to a supported format"""

    def __init__(self, manifest: project.Manifest, convert_config=None):
        self.config = convert_config or config.snapshot_config()
        self.output_dir = manifest.output_dir

        self.convert_timeout = float(self.config.CONVERT_TIMEOUT or 0) or None
        self.convert_svg_func = None

        svgs = [name for name, source in manifest.costumes.items()
                if source and name.endswith(".svg")]
        if self.config.CONVERT_COSTUMES and svgs:
            self.convert_svg_func = convert_svg.get_svg_function(self.config)
            if self.convert_svg_func:
                self._convert(manifest.costumes, svgs, self.convert_costume,
                              self.convert_svg_func.use_workers)
            else:
                logger.warning("Using Pygame for SVG rendering.")

        if self.config.CONVERT_SOUNDS and manifest.sounds:
            command = shlex.split(self.config.MP3_COMMAND)
            if command and shutil.which(command[0]):
                self._convert(manifest.sounds, list(manifest.sounds.items()), self.convert_sound, True)
            else:
                logger.error("MP3 converter is unavailable. Keeping original sounds.")

    def _convert(self, assets, items, convert, parallel):
        """Create workers only for converters that can run concurrently."""
        if parallel and len(items) > 1:
            with ThreadPoolExecutor(max_workers=int(self.config.CONVERT_THREADS)) as pool:
                assets.update(pool.map(convert, items))
        else:
            assets.update(map(convert, items))

    def convert_costume(self, md5ext):
        """
        At this point, the costume has been saved to the output folder
        using the md5ext as the filename.

        If the md5ext indicates that the image is an SVG, attempt to
        convert it.

        The new filename after conversion will be returned.
        """
        # Default to no change in the filename
        new_md5ext = md5ext

        # Get the file extension
        ext = md5ext.rpartition('.')[2]

        # Convert SVG assets
        if ext == "svg" and path.isfile(path.join(self.output_dir, "assets", md5ext)):
            new_md5ext = self.convert_svg(md5ext)

        # If the output file doesn't exist, use a fallback
        assets_dir = path.join(self.output_dir, "assets")
        if not path.isfile(path.join(assets_dir, new_md5ext)):
            logger.warning("Failed to locate %s after conversion.",
                           new_md5ext)

            new_md5ext = convert_svg.fallback_image(
                "", assets_dir, md5ext, self.config)

        return md5ext, new_md5ext

    def convert_sound(self, md5ext_oldnew):
        """
        Converts a sound and saves it to the output folder. The
        filename is the same as the md5ext unless a problem prevented
        the asset from being extracted or downloaded.
        """
        md5ext, filename = md5ext_oldnew

        # Get the file extension
        ext = filename.partition('.')[2] if filename is not None else None

        # Convert MP3 assets
        if ext == "mp3":
            filename = self.convert_mp3(filename)

        return md5ext, filename

    def convert_mp3(self, md5ext):
        """Converts an mp3 asset to wav"""
        stem = path.splitext(md5ext)[0]

        # Get the new md5ext reflecting the conversion
        new_md5ext = stem + '-mp3.wav'

        # Get the input and output paths
        asset_path = path.join(self.output_dir, "assets", md5ext)
        save_path = path.join(self.output_dir, "assets", new_md5ext)

        # Possibly don't reconvert the asset
        if path.isfile(save_path) and not self.config.RECONVERT_SOUNDS:
            logger.debug(
                "Skipping conversion of mp3 '%s' (already converted)", md5ext)
            return new_md5ext

        if assets.run_converter(self.config.MP3_COMMAND, asset_path, save_path, self.convert_timeout):
            return new_md5ext
        return md5ext

    def convert_svg(self, md5ext):
        """Converts an svg asset to png"""
        # Get the input and output paths
        output_dir = path.join(self.output_dir, "assets")
        svg_path = path.join(output_dir, md5ext)

        # Some blank svg files fail to convert with cairosvg
        # Use a fallback pre-converted png image instead
        if md5ext in self.config.BLANK_SVG_HASHES:
            logger.debug("Using fallback image for blank svg %s", md5ext)
            return convert_svg.fallback_image("", output_dir, md5ext, self.config)

        # Convert the svg with the configured method
        new_md5ext = self.convert_svg_func(svg_path, output_dir, md5ext)

        # Use a fallback image if conversion failed
        if new_md5ext is None:
            return convert_svg.fallback_image("", output_dir, md5ext, self.config)
        return new_md5ext
