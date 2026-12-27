"""
convert_svg.py

Handles svg conversion.
"""

import logging
import os
import shlex
import shutil
import tempfile
from xml.etree.ElementTree import ParseError
from functools import partial
from os import path

from .. import config
from . import assets

logger = logging.getLogger(__name__)


def get_svg_function(svg_config=None):
    """
    Attempts find a way to convert SVG files. If USE_SVG_CMD is
    enabled, either the command will be used or nothing.

    Returns `None` if no conversion method could be found.
    """
    if svg_config is None:
        svg_config = config.snapshot_config()

    # If the command is enabled, try to use it
    if svg_config.USE_SVG_CMD:
        func = _convert_svg_cmd(svg_config)
        if func is not None:
            return func
        logger.warning(
            "Attempting to import cairosvg for SVG support.")

    # Try to use cairosvg
    func = _convert_svg_cairo(svg_config)
    if func is not None:
        return func

    logger.error((
        "SVG conversion is enabled but cairosvg does not "
        "appear to be installed. Consider configuring "
        "Inkscape under Asset settings in the GUI."
    ))

    # Failed
    return None


def uses_workers(use_workers):
    """
    Decorator used to mark whether a function is thread safe.
    """
    def decorator(func):
        func.use_workers = use_workers
        return func
    return decorator


def _convert_svg_cairo(svg_config):
    """
    Attempts to import cairosvg and return a function
    which uses cairosvg to convert an SVG to a PNG.
    """
    homebrew_lib = "/opt/homebrew/lib"
    if path.isdir(homebrew_lib):
        fallback_path = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
        fallback_dirs = fallback_path.split(os.pathsep) if fallback_path else []
        if homebrew_lib not in fallback_dirs:
            fallback_dirs.insert(0, homebrew_lib)
            os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = os.pathsep.join(
                fallback_dirs)

    try:
        import cairosvg
    except ImportError:
        return None
    except OSError:
        logger.warning("Package cairosvg is not installed correctly.")
        return None

    @uses_workers(False)
    def convert_svg(svg_path, output_dir, md5ext):
        # Get the output path
        filename = f"{md5ext.rpartition('.')[0]}-svg-{svg_config.SVG_SCALE}x.png"
        png_path = path.join(output_dir, filename)

        # Verify the file hasn't already been converted
        if not svg_config.RECONVERT_IMAGES and path.isfile(png_path):
            logger.debug(
                "Skipping conversion of %s, already converted.", md5ext)
            return filename

        # Publish only a complete PNG. A failed render must not poison the cache.
        try:
            with tempfile.TemporaryDirectory(dir=output_dir) as tmp:
                rendered = path.join(tmp, filename)
                cairosvg.svg2png(url=svg_path, write_to=rendered, scale=svg_config.SVG_SCALE)
                normalize_png_alpha(rendered)
                os.replace(rendered, png_path)
        except (ValueError, ParseError, OSError, OverflowError) as exc:
            logger.warning("Using a blank costume for %s (%s)", md5ext, exc)
            return None
        return filename

    return convert_svg


def _convert_svg_cmd(svg_config):
    """
    Attempts to verify that the SVG_COMMAND is valid and returns the
    function which uses the command to convert an SVG to a PNG.
    """
    # Verify the command exists
    command = shlex.split(svg_config.SVG_COMMAND)
    prog = command[0] if command else ""
    if not prog or shutil.which(prog) is None:
        logger.error((
            "SVG conversion with a command is enabled "
            "but '%s' does not appear to be installed."),
            prog
        )
        return None
    return uses_workers(True)(partial(convert_svg_cmd, svg_config=svg_config))


@uses_workers(True)
def convert_svg_cmd(svg_path, output_dir, md5ext, svg_config=None):
    """
    Converts the svg using the configured command. The md5ext is
    used for logging purposes.
    """
    if svg_config is None:
        svg_config = config.snapshot_config()

    # Get the output path
    filename = f"{md5ext.rpartition('.')[0]}-svg-{svg_config.SVG_SCALE}x.png"
    png_path = path.join(output_dir, filename)

    # Verify the file hasn't already been converted
    if not svg_config.RECONVERT_IMAGES and path.isfile(png_path):
        logger.debug(
            "Skipping conversion of %s, already converted.", md5ext)
        return filename

    logger.debug("Converting %s to PNG using a command.", md5ext)

    success = assets.run_converter(
        svg_config.SVG_COMMAND, svg_path, png_path, svg_config.CONVERT_TIMEOUT,
        postprocess=normalize_png_alpha,
        DPI=svg_config.BASE_DPI * svg_config.SVG_SCALE, SCALE=svg_config.SVG_SCALE,
    )
    return filename if success else None


@uses_workers(True)
def fallback_image(_svg_path, output_dir, md5ext, svg_config=None):
    """Save a blank PNG image instead of converting."""
    if svg_config is None:
        svg_config = config.snapshot_config()

    logger.debug("Saving fallback PNG for %s.", md5ext)

    # Get the output filename
    filename = f"{md5ext.rpartition('.')[0]}-fallback.png"
    png_path = path.join(output_dir, filename)

    # Save the fallback image
    with open(png_path, 'wb') as image_file:
        image_file.write(svg_config.FALLBACK_IMAGE)

    return filename


def normalize_png_alpha(png_path):
    """
    Ensure converted SVG PNGs keep alpha and do not carry a black matte.

    Some converters and image pipelines leave fully transparent pixels with
    black RGB values. Those pixels are invisible until a later scale/rotate
    operation samples across the edge. Only pixels touching visible artwork
    are bled; the empty background stays fully transparent black.
    """
    try:
        from PIL import Image
    except ImportError:
        return

    import numpy as np

    try:
        with Image.open(png_path) as source:
            original_mode = source.mode
            image = source.convert("RGBA")
    except OSError:
        logger.exception("Failed to normalize alpha for '%s'", png_path)
        return

    if image.getchannel("A").getextrema() == (255, 255):
        _clear_uniform_edge_background(image)

    pixels = np.array(image)
    # Dilate the visibility mask by one pixel horizontally and vertically.
    # Only the outer ring needs RGB samples, even on a large empty canvas.
    visible = pixels[:, :, 3] != 0
    horizontal = visible.copy()
    horizontal[:, 1:] |= visible[:, :-1]
    horizontal[:, :-1] |= visible[:, 1:]
    edge = horizontal.copy()
    edge[1:] |= horizontal[:-1]
    edge[:-1] |= horizontal[1:]
    edge &= ~visible
    y, x = np.nonzero(edge)
    if y.size:
        # Transparent neighbors have zero weight. Keep the original alpha,
        # and round half to even just like Python's round().
        sums = np.zeros((y.size, 3), dtype=np.uint16)
        counts = np.zeros(y.size, dtype=np.uint8)
        height, width = visible.shape
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if not (dx or dy):
                    continue
                ny, nx = y + dy, x + dx
                valid = (ny >= 0) & (ny < height) & (nx >= 0) & (nx < width)
                valid[valid] = visible[ny[valid], nx[valid]]
                sums[valid] += pixels[ny[valid], nx[valid], :3]
                counts[valid] += 1
        pixels[y, x, :3] = np.rint(sums / counts[:, None])

    if y.size or original_mode != "RGBA":
        Image.fromarray(pixels).save(png_path)


def _clear_uniform_edge_background(image):
    """Make a solid converter-added edge background transparent."""
    pixels = image.load()
    width, height = image.size
    corner_colors = [
        pixels[0, 0][:3],
        pixels[width - 1, 0][:3],
        pixels[0, height - 1][:3],
        pixels[width - 1, height - 1][:3],
    ]

    background = max(set(corner_colors), key=corner_colors.count)
    if corner_colors.count(background) < 3:
        return

    # Blank or solid costumes must remain solid.
    if all(low == high for low, high in image.getextrema()):
        return

    stack = []
    seen = set()
    for x in range(width):
        stack.append((x, 0))
        stack.append((x, height - 1))
    for y in range(height):
        stack.append((0, y))
        stack.append((width - 1, y))

    clear_pixels = []
    while stack:
        x, y = stack.pop()
        if (x, y) in seen:
            continue
        seen.add((x, y))

        if pixels[x, y][:3] != background:
            continue

        clear_pixels.append((x, y))
        if x > 0:
            stack.append((x - 1, y))
        if x < width - 1:
            stack.append((x + 1, y))
        if y > 0:
            stack.append((x, y - 1))
        if y < height - 1:
            stack.append((x, y + 1))

    if len(clear_pixels) == width * height:
        return

    for x, y in clear_pixels:
        pixels[x, y] = (*background, 0)
