"""Exercise the browser and worker without opening a native Tk window."""

from concurrent.futures import Future
from hashlib import md5
import json
from pathlib import Path
import queue
import tkinter as tk
from unittest.mock import Mock, patch

import pytest
import requests

from sb3topy import config, main, project, unpacker
from sb3topy.gui.app import App
from sb3topy.gui.examples import Example, ExamplesFrame, read_examples
from sb3topy.gui.output import OutputFrame


@pytest.fixture
def browser(tmp_path, monkeypatch):
    before = config.get_config()
    root = tk.Tcl()
    App.read_config(root)
    root.setvar("PROJECT_PATH", "mine.sb3")
    root.setvar("OUTPUT_PATH", "output")
    root.write_config = lambda: App.write_config(root)
    root.run_main = Mock()
    frame = object.__new__(ExamplesFrame)
    frame.app = root
    frame.examples = [Example(item) for item in read_examples()]
    frame.example = None
    root.mode = tk.StringVar(root, value="examples")
    for name in (
        "download_link",
        "username",
        "userlink",
        "project_desc",
        "project_viewer",
        "project_link",
    ):
        setattr(frame, name, tk.StringVar(root))
    for name in (
        "thumbnail",
        "download_button",
        "download_run_button",
        "redownload_button",
        "run_button",
        "listbox",
    ):
        setattr(frame, name, Mock())
    frame.download_link.trace_add("write", frame.download_changed)
    frame._pending_image = None
    frame._placeholder = object()
    monkeypatch.setattr("sb3topy.gui.examples.path.expanduser", lambda _: str(tmp_path))
    try:
        yield frame
    finally:
        config.set_config(before)


def test_every_example_has_its_own_output_and_preserves_local_inputs(browser):
    destinations = set()
    for i, example in enumerate(browser.examples):
        example.thumb_image = object()
        browser.listbox.curselection.return_value = (i,)
        browser.listbox_changed(None)
        browser.download_project()
        settings = browser.app.run_main.call_args.args[0]
        assert settings.PROJECT_URL == example.download_link
        assert unpacker.project_id_from_url(example.view_link) == example.id
        assert not settings.PROJECT_PATH and not settings.AUTORUN
        assert settings.OUTPUT_PATH.endswith("_" + example.id)
        destinations.add(settings.OUTPUT_PATH)
    assert len(destinations) == len(browser.examples) > 0
    assert browser.app.getvar("PROJECT_PATH") == "mine.sb3"
    assert browser.app.getvar("OUTPUT_PATH") == "output"


def test_custom_url_cannot_overwrite_selected_example_or_inherit_hash(browser):
    browser.example = browser.examples[0]
    browser.example.sha256 = "expected"
    browser.download_link.set(" https://scratch.mit.edu/projects/321/editor/ ")
    browser.download_run_project()
    settings = browser.app.run_main.call_args.args[0]
    assert Path(settings.OUTPUT_PATH).name == "project_321"
    assert settings.AUTORUN and settings.JSON_SHA is None
    assert settings.OUTPUT_PATH != browser.example_output_path()


def test_empty_catalog_and_late_thumbnail_response(browser):
    browser.switch_to()
    assert not browser.example_is_downloaded()
    old = Future()
    old.set_result(object())
    browser._pending_image = Future()
    browser.thumbnail.reset_mock()
    browser._show_thumbnail(browser.examples[0], old)
    browser.thumbnail.configure.assert_not_called()


def test_settings_are_typed_and_invalid_edits_are_atomic(browser):
    browser.app.setvar("WARP_TIME", "0.375")
    browser.app.setvar("TARGET_FPS", "45")
    browser.app.setvar("DRAW_FPS", "1")
    assert browser.app.write_config()
    assert config.TARGET_FPS == 45 and config.WARP_TIME == 0.375 and config.DRAW_FPS is True
    browser.app.setvar("TARGET_FPS", "60")
    browser.app.setvar("SVG_SCALE", "0")
    with patch("sb3topy.gui.app.messagebox.showerror") as warning:
        assert not browser.app.write_config()
    warning.assert_called_once()
    assert config.TARGET_FPS == 45


def test_thumbnail_timeout_leaves_download_actions_available():
    example = Example(read_examples()[0])
    with patch("requests.get", side_effect=requests.Timeout()) as get:
        assert example.fetch_thumbnail() is None
    assert get.call_args.kwargs["timeout"]


def test_worker_failure_is_not_displayed_as_complete():
    frame = object.__new__(OutputFrame)
    frame.queue = queue.Queue()
    frame.process = Mock()
    frame.text = Mock()
    frame.status = Mock()
    frame.finished = False
    with (
        patch("sb3topy.main.run", return_value=False),
        patch("sb3topy.pkg_log.config_queue"),
        patch("sb3topy.pkg_log.config_logger"),
    ):
        main._run_worker(frame.queue, config.snapshot_config())
    frame.update_loop()
    frame.status.set.assert_called_once_with("Failed")
    assert frame.finished


def response(payload):
    result = requests.Response()
    result.status_code = 200
    result._content_consumed = True
    result._content = payload
    return result


def test_asset_download_deduplicates_names_and_verifies_content(tmp_path):
    data = b"fixture"
    name = md5(data).hexdigest() + ".png"
    target = {
        "name": "Stage",
        "isStage": True,
        "blocks": {},
        "sounds": [],
        "costumes": [{"md5ext": name}] * 2,
    }
    replies = [
        response(b'{"project_token":"token"}'),
        response(json.dumps({"targets": [target]}).encode()),
        response(data),
    ]
    manifest = project.Manifest(tmp_path)
    with patch("requests.get", side_effect=replies) as get:
        assert unpacker.download_project(manifest, "123") is not None
    assert get.call_count == 3
    assert (tmp_path / "assets" / name).read_bytes() == data
    assert manifest.costumes == {name: name}


def test_project_url_requires_a_real_project_id():
    assert unpacker.project_id_from_url("https://example.com/123") is None
    assert unpacker.project_id_from_url("project-v3.sb3") is None
    assert unpacker.project_id_from_url("123") == "123"
    assert unpacker.project_id_from_url("https://scratch.mit.edu/projects/123/#editor") == "123"


def test_invalid_catalog_item_does_not_hide_valid_entries(tmp_path, monkeypatch):
    catalog = tmp_path / "catalog.json"
    valid = {"id": 123, "name": "Example", "author": "Author"}
    catalog.write_text(json.dumps([{}, {"id": None}, valid]))
    monkeypatch.setattr(config, "EXAMPLES_PATH", catalog)
    assert read_examples() == [valid]
