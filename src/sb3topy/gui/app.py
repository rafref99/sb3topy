"""Manage the converter window, configuration and background worker."""

from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from .. import config, main
from ..config.config import all_defaults
from .convert import ConvertFrame
from .examples import ExamplesFrame
from .output import OutputFrame
from .settings import SettingsFrame
from .sidebar import Sidebar
from . import style

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

try:
    from tkinterdnd2 import TkinterDnD
except ImportError:
    _BaseWindow = ctk.CTk
    DRAG_DROP_AVAILABLE = False
else:
    class _BaseWindow(ctk.CTk, TkinterDnD.DnDWrapper):
        """CustomTkinter root with optional native file drop support."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.TkdndVersion = TkinterDnD._require(self)

    DRAG_DROP_AVAILABLE = True


def run_app():
    """Runs the GUI App"""
    App().mainloop()


class App(_BaseWindow):
    """Main App class"""

    def __init__(self):
        super().__init__()
        style.apply_window(self)
        self._apply_icon()
        self.scale = 1.0

        # Create config variables
        self.read_config()

        self.mode = ctk.StringVar()
        self.mode.trace_add('write', self.cb_mode)

        sidebar = Sidebar(self, self.mode)
        self.convert = ConvertFrame(self)
        self.examples = ExamplesFrame(self)
        self.output = OutputFrame(self)
        self.settings = SettingsFrame(self)

        sidebar.grid(column=0, row=0, sticky="NSEW")
        self.convert.grid(column=1, row=0, sticky="NSWE")
        self.examples.grid(column=1, row=0, sticky="NSEW")
        self.output.grid(column=1, row=0, sticky="NSWE")
        self.settings.grid(column=1, row=0, sticky="NSWE")

        self.columnconfigure(0, minsize=170)
        self.columnconfigure(1, minsize=300, weight=1)
        self.rowconfigure(0, minsize=300, weight=1)

        self.mode.set(config.DEFAULT_GUI_TAB)

    def _apply_icon(self):
        """Set the window icon from the repo root icon asset."""
        icon_path = Path(__file__).resolve().parents[3] / "icon.png"
        if not icon_path.is_file():
            return

        try:
            import tkinter as tk
            self._window_icon = tk.PhotoImage(file=str(icon_path))
            self.iconphoto(True, self._window_icon)
        except Exception:
            pass

    def cb_mode(self, *_):
        """Called when the mode switches"""
        self.convert.grid_remove()
        self.examples.grid_remove()
        self.output.grid_remove()
        self.settings.grid_remove()

        mode = self.mode.get()
        if mode == "convert":
            self.convert.grid()
        elif mode == "examples":
            self.examples.grid()
            self.examples.switch_to()
        elif mode == "output":
            self.output.grid()
            self.output.switch_to()
        elif mode == "settings":
            self.settings.grid()
            self.settings.switch()

    def run_main(self, run_config=None):
        """Runs the converter with the current config"""
        self.mode.set("output")
        if self.output.process is not None and not self.output.finished:
            messagebox.showinfo("Conversion running", "Wait for the current conversion to finish.",
                                parent=self)
            return
        process, queue = main.run_mp(run_config)
        self.output.start_watching(process, queue)

    def read_config(self):
        """Populate named Tk variables, converting GUI-specific units once."""
        for name in GUI_SETTINGS:
            value = getattr(config, name)
            if name == "MASTER_VOLUME":
                value = round(value * 100)
            if value is None:
                value = False if name == "AUTOLOAD_CONFIG" else ""
            self.setvar(name, value)

    def write_config(self):
        """Validate all fields before changing any converter settings."""
        values = {}
        for name in GUI_SETTINGS:
            raw = self.getvar(name)
            try:
                values[name] = setting_value(name, raw)
            except (TypeError, ValueError, OverflowError):
                messagebox.showerror("Invalid setting", f"Check the value of {name}.", parent=self)
                return False
        config.set_config(values)
        return True


# The same names drive both directions. Tcl returns strings for edited entries
# even when the initial value was an integer or a floating-point number.
GUI_SETTINGS = """
    AUTORUN JSON_SHA CONVERT_ASSETS PARSE_PROJECT COPY_ENGINE CONFIG_PATH AUTOLOAD_CONFIG
    OUTPUT_PATH PROJECT_PATH PROJECT_URL VERIFY_ASSETS FRESHEN_ASSETS RECONVERT_SOUNDS
    RECONVERT_IMAGES DOWNLOAD_THREADS CONVERT_THREADS CONVERT_TIMEOUT USE_SVG_CMD SVG_COMMAND
    SVG_SCALE CONVERT_COSTUMES CONVERT_SOUNDS MP3_COMMAND LEGACY_LISTS VAR_TYPES
    ARG_TYPES LIST_TYPES SOLO_BROADCASTS WARP_ALL DISABLE_ANY_CAST AGGRESSIVE_NUM_CAST
    CHANGED_NUM_CAST DISABLE_STR_CAST DISABLE_INT_CAST TARGET_FPS TURBO_MODE WORK_TIME_INV
    WARP_TIME STAGE_WIDTH STAGE_HEIGHT DISPLAY_WIDTH DISPLAY_HEIGHT ALLOW_RESIZE
    SCALED_DISPLAY FS_SCALE DYNAMIC_TITLE TITLE AUDIO_CHANNELS MASTER_VOLUME MAX_CLONES
    MAX_LIST TURBO_HOTKEY FULLSCREEN_HOTKEY DEBUG_HOTKEYS DRAW_FPS USERNAME RANDOM_SEED
    LOG_LEVEL DEBUG_JSON FORMAT_JSON OVERWRITE_ENGINE
""".split()


def setting_value(name, value):
    if name == "RANDOM_SEED":
        return optional_int(value)
    if name == "MASTER_VOLUME":
        return max(0, min(100, int(value))) / 100
    if name == "JSON_SHA":
        return None if value in ("", "0", 0) else value
    default = all_defaults[name]
    if isinstance(default, bool):
        return tkbool(value)
    parsed = type(default)(value)
    if name in {"STAGE_WIDTH", "STAGE_HEIGHT", "DISPLAY_WIDTH", "DISPLAY_HEIGHT",
                "SVG_SCALE", "CONVERT_THREADS", "DOWNLOAD_THREADS", "WORK_TIME_INV",
                "FS_SCALE", "AUDIO_CHANNELS"} and parsed <= 0:
        raise ValueError(name)
    return parsed


def tkbool(value):
    """
    False for '0' and falsey values, otherwise true

    tk checkboxes use '1' and '0' for True and False
    """
    return False if value == '0' else bool(value)


def optional_int(value):
    """Convert an optional GUI integer, preserving an empty value as None."""
    if value is None or not str(value).strip():
        return None
    return int(value)
