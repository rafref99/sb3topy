"""Regression cases for input validation, generation and asset recovery."""

import copy
from hashlib import md5
import json
import sys
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import pytest
import requests
from PIL import Image

from sb3topy import config, main, parser, project, unpacker
from sb3topy.packer import packer
from sb3topy.parser import linter, sanitizer
from sb3topy.unpacker import assets, convert_svg


def settings(**overrides):
    values = config.snapshot_config().to_dict()
    values.update(
        PROJECT_URL="",
        PROJECT_PATH="",
        AUTORUN=False,
        PARSE_PROJECT=True,
        COPY_ENGINE=True,
        CONVERT_ASSETS=True,
        VERIFY_ASSETS=True,
        JSON_SHA=None,
    )
    values.update(overrides)
    return config.ConfigSnapshot(values)


def block(opcode, next_id=None, **inputs):
    return {
        "opcode": opcode,
        "next": next_id,
        "parent": None,
        "inputs": inputs,
        "fields": {},
        "shadow": False,
        "topLevel": False,
    }


def stage():
    return {
        "name": "Stage",
        "isStage": True,
        "variables": {},
        "lists": {},
        "blocks": {},
        "sounds": [],
        "costumes": [],
        "volume": 100,
        "currentCostume": 0,
        "layerOrder": 0,
    }


def save_source(tmp_path, target):
    source = tmp_path / "input.sb3"
    with ZipFile(source, "w") as archive:
        archive.writestr("project.json", json.dumps({"targets": [target]}))
    return str(source)


def test_repeated_parse_keeps_source_and_svg_centers_unchanged(tmp_path):
    target = stage()
    name = "a" * 32
    target["costumes"] = [
        {"name": "A", "md5ext": name + ".svg", "rotationCenterX": 4, "rotationCenterY": 6}
    ]
    target["blocks"] = {"hat": block("event_whenflagclicked", "next"), "next": block("looks_show")}
    sb3 = project.Project({"targets": [target]})
    original = copy.deepcopy(sb3.json)
    manifest = project.Manifest(tmp_path)
    manifest.costumes[name + ".svg"] = name + "-svg-2x.png"
    first = parser.parse_project(sb3, manifest)
    assert "'center': (8, 12)" in first
    assert "self.shown = True" in first
    assert first == parser.parse_project(sb3, manifest)
    assert sb3.json == original


@pytest.mark.parametrize("opcode", ["control_forever", "control_repeat_until", "control_while"])
def test_empty_loop_yields_to_pygame(tmp_path, opcode):
    target = stage()
    target["blocks"] = {"hat": block("event_whenflagclicked", "loop"), "loop": block(opcode)}
    code = parser.parse_project(project.Project({"targets": [target]}), project.Manifest(tmp_path))
    assert "await self.yield_()" in code


@pytest.mark.parametrize("cycle", ["next", "substack"])
def test_cycle_rejected_without_overwriting_previous_project(tmp_path, cycle):
    target = stage()
    loop = block("control_forever")
    if cycle == "next":
        loop["next"] = "loop"
    else:
        loop["inputs"]["SUBSTACK"] = [2, "loop"]
    target["blocks"] = {"hat": block("event_whenflagclicked", "loop"), "loop": loop}
    (tmp_path / "project.py").write_text("previous")
    (tmp_path / "engine").mkdir()
    (tmp_path / "engine" / "config.py").write_text("custom")
    assert not main.run(settings(OUTPUT_PATH=tmp_path, PROJECT_PATH=save_source(tmp_path, target)))
    assert (tmp_path / "project.py").read_text() == "previous"
    assert (tmp_path / "engine" / "config.py").read_text() == "custom"


def test_invalid_and_oversized_json_fail_cleanly(tmp_path):
    source = tmp_path / "project.json"
    manifest = project.Manifest(tmp_path / "out")
    for value in ("{", "null", '{"targets":[null]}', '{"targets":[]}'):
        source.write_text(value)
        assert unpacker.extract_project(manifest, str(tmp_path)) is None
    source.write_text(json.dumps({"targets": [stage()]}))
    assert unpacker.extract_project(manifest, tmp_path, settings(MAX_PROJECT_BYTES=16)) is None


def test_rejected_asset_names_and_numeric_literals():
    assert not sanitizer.valid_md5ext("z" * 32 + ".exe")
    assert not sanitizer.valid_md5ext(None)
    assert sanitizer.valid_md5ext("a" * 32 + ".jpeg")
    assert sanitizer.numeric_literal("Infinity") == "math.inf"
    assert sanitizer.numeric_literal("not a number") == "0"


def test_missing_assets_are_reported_and_do_not_reference_stale_files(tmp_path):
    target = stage()
    image, sound = "a" * 32 + ".svg", "b" * 32 + ".wav"
    target["costumes"] = [{"name": "lost", "md5ext": image}]
    target["sounds"] = [{"name": "silent", "md5ext": sound}]
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / image).write_bytes(b"bad cache")
    assert main.run(settings(OUTPUT_PATH=tmp_path, PROJECT_PATH=save_source(tmp_path, target)))
    report = json.loads((tmp_path / "compatibility-report.json").read_text())
    assert report["assets"] == {"missing_costumes": [image], "missing_sounds": [sound]}
    assert (tmp_path / "project.py").read_text().count("'path': None") == 2


def test_directory_repairs_corrupt_cache_and_preserves_good_data_on_failure(tmp_path):
    content = b"good"
    name = md5(content).hexdigest() + ".png"
    target = stage()
    target["costumes"] = [{"name": "costume", "md5ext": name}]
    (tmp_path / "project.json").write_text(json.dumps({"targets": [target]}))
    (tmp_path / name).write_bytes(content)
    manifest = project.Manifest(tmp_path / "out")
    dest = tmp_path / "out" / "assets" / name
    dest.write_bytes(b"partial")
    unpacker.extract_project(manifest, tmp_path, settings())
    assert dest.read_bytes() == content
    (tmp_path / name).write_bytes(b"broken")
    unpacker.extract_project(manifest, tmp_path, settings(FRESHEN_ASSETS=True))
    assert manifest.costumes[name] is None
    assert dest.read_bytes() == content
    assert list(dest.parent.iterdir()) == [dest]


def test_catalog_shadow_blocks_are_not_reported_as_unsupported():
    target = stage()
    target["blocks"] = {
        "prototype": {"opcode": "procedures_prototype", "shadow": True},
        "menu": {"opcode": "looks_costume", "shadow": True, "fields": {"COSTUME": ["a"]}},
        "real": {"opcode": "unmapped"},
    }
    report = linter.lint_project({"targets": [target]})
    assert report["stats"]["blocks"] == 3
    assert [item["opcode"] for item in report["unsupported_blocks"]] == ["unmapped"]


def test_svg_averages_only_visible_pixels_once(tmp_path):
    path = tmp_path / "a.png"
    image = Image.new("RGBA", (4, 3))
    image.putpixel((0, 0), (2, 11, 254, 1))
    image.putpixel((0, 2), (3, 12, 255, 255))
    image.save(path)
    convert_svg.normalize_png_alpha(path)
    with Image.open(path) as result:
        assert result.getpixel((1, 1)) == (2, 12, 254, 0)
        assert result.getpixel((0, 0)) == (2, 11, 254, 1)
        assert result.getpixel((2, 1)) == (0, 0, 0, 0)


def test_svg_command_keeps_worker_flag_and_zero_timeout_means_unlimited(tmp_path):
    with patch("shutil.which", return_value="converter"):
        convert = convert_svg.get_svg_function(
            settings(USE_SVG_CMD=True, SVG_COMMAND="converter {INPUT} {OUTPUT}", CONVERT_TIMEOUT=0)
        )
    assert convert.use_workers
    with patch("subprocess.run") as run:
        assert convert("input.svg", str(tmp_path), "input.svg") is None
    assert run.call_args.kwargs["timeout"] is None


def test_engine_copy_failure_preserves_working_engine(tmp_path):
    engine = tmp_path / "engine"
    engine.mkdir()
    original = engine / "runtime.py"
    original.write_text("custom")
    with patch.object(packer, "create_config", side_effect=OSError("cannot write")):
        with pytest.raises(OSError):
            packer.copy_engine(project.Manifest(tmp_path), settings(OVERWRITE_ENGINE=True))
    assert original.read_text() == "custom"
    packer.copy_engine(project.Manifest(tmp_path), settings(OVERWRITE_ENGINE=False))
    assert list(engine.iterdir()) == [original]


def test_gui_launch_resolves_relative_paths_once(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("project").mkdir()
    Path("project/project.py").touch()
    with patch.object(packer.subprocess, "Popen") as process:
        assert packer.launch_project("project")
    assert Path(process.call_args.args[0][1]) == tmp_path / "project/project.py"


def test_download_timeout_is_a_clean_failure(tmp_path):
    with patch("requests.get", side_effect=requests.Timeout()) as get:
        assert not main.run(settings(PROJECT_URL="123", OUTPUT_PATH=tmp_path))
    assert get.call_args.kwargs["timeout"] == 30


def test_explicit_local_source_overrides_url_in_config_file(tmp_path):
    saved = config.get_config()
    settings_file = tmp_path / "settings.json"
    settings_file.write_text(json.dumps({"PROJECT_URL": "https://scratch.mit.edu/projects/123/"}))
    try:
        config.parse_args(["-c", str(settings_file), "local.sb3", "out"])
        assert config.PROJECT_PATH == "local.sb3" and not config.PROJECT_URL
    finally:
        config.set_config(saved)


@pytest.mark.parametrize("exit_code", [0, 1])
def test_external_converter_publishes_only_complete_results(tmp_path, exit_code):
    folder = tmp_path / "folder with spaces"
    folder.mkdir()
    source = folder / "source.mp3"
    source.write_bytes(b"new")
    output = folder / "converted.wav"
    output.write_bytes(b"previous")
    script = folder / "fake converter.py"
    script.write_text(
        "import sys, shutil\n"
        "shutil.copyfile(sys.argv[1], sys.argv[2])\n"
        "sys.exit(int(sys.argv[3]))\n"
    )
    command = f'"{sys.executable}" "{script}" {{INPUT}} {{OUTPUT}} {exit_code}'
    assert assets.run_converter(command, source, output, timeout=10) == (exit_code == 0)
    assert output.read_bytes() == (b"new" if exit_code == 0 else b"previous")
    assert set(folder.iterdir()) == {source, script, output}
