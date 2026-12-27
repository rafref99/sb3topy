"""Browse, download and launch curated Scratch projects."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import logging
import tkinter as tk
import customtkinter as ctk
import webbrowser
from os import path
from tkinter import messagebox
from PIL import Image

try:
    import requests
except ImportError:
    requests = None

from .. import config
from .. import packer
from ..unpacker import project_id_from_url
from ..parser import sanitizer
from . import style

logger = logging.getLogger(__name__)


class Example:
    """
    Represents an example project
    """

    def __init__(self, example):
        self.name = example['name']
        self.id = str(example['id'])
        self.download_link = f"https://scratch.mit.edu/projects/{self.id}/"
        self.thumb_link = f"https://cdn2.scratch.mit.edu/get_image/project/{self.id}_480x360.png"
        self.thumb_image = None
        viewer, _, self.description = example.get("description", "").partition("\n")
        self.viewer = viewer or self.name
        self.view_link = example.get("link", self.download_link)
        self.username = "@" + example["author"]
        self.user_link = f"https://scratch.mit.edu/users/{example['author']}/"
        self.sha256 = example.get("sha256", "")
        self.config = example.get("config", {})

    def fetch_thumbnail(self):
        """Fetch and decode off the Tk thread. Only Tk may create a CTkImage."""
        if requests is None:
            return None
        try:
            response = requests.get(self.thumb_link, timeout=(3, 8))
            response.raise_for_status()
            with Image.open(BytesIO(response.content)) as image:
                return image.convert("RGBA")
        except (requests.RequestException, OSError, ValueError, Image.DecompressionBombError) as exc:
            logger.warning("Thumbnail unavailable for %s: %s", self.id, exc)
            return None


def read_examples():
    """Reads and returns the examples.json data"""
    # Get the path to the examples file
    if config.EXAMPLES_PATH is None:
        examples_path = path.join(path.dirname(__file__), "examples.json")
    else:
        examples_path = config.EXAMPLES_PATH

    # Attempt to read the json file
    try:
        with open(examples_path, encoding="utf-8") as examples_file:
            items = json.load(examples_file)
        if not isinstance(items, list):
            raise ValueError("Expected a list of examples")
        return [item for item in items if isinstance(item, dict)
                and str(item.get("id", "")).isascii() and str(item.get("id", "")).isdigit()
                and isinstance(item.get("name"), str) and isinstance(item.get("author"), str)
                and isinstance(item.get("description", ""), str)]
    except OSError:
        logger.exception(
            "Failed to load examples json '%s'", examples_path)
        return []
    except ValueError:
        logger.exception("Failed to parse examples json '%s'", examples_path)
        return []


class ExamplesFrame(ctk.CTkFrame):
    """
    Handles the Examples tab
    """

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs, fg_color=style.APP_BG)
        self.app = app

        header = style.page_header(
            self, "Examples",
            "Download curated Scratch projects into your local examples folder.")

        # Create components
        content = ctk.CTkFrame(self, fg_color="transparent")
        list_frame = style.section(content, "Projects")
        self.examples_list = ctk.StringVar()
        # CustomTkinter does not have a Listbox, using tk.Listbox for now but styled
        self.listbox = tk.Listbox(
            list_frame, height=20, listvariable=self.examples_list,
            bg="#111827", fg="#f8fafc", selectbackground="#2563eb",
            selectforeground="#ffffff", activestyle="none",
            borderwidth=0, highlightthickness=0, font=("TkDefaultFont", 12))

        project_frame = style.section(content)

        # CTkLabel retains the last rendered image when given image=None.
        self._placeholder = ctk.CTkImage(light_image=Image.new("RGBA", (1, 1)), size=(1, 1))
        self.thumbnail = ctk.CTkLabel(
            project_frame, text="Select a project", text_color=style.MUTED,
            fg_color=style.SURFACE_ALT, corner_radius=8)

        self.download_link = ctk.StringVar(self)
        self._thumbnails = ThreadPoolExecutor(max_workers=2)
        self._pending_image = None

        download_frame = ctk.CTkFrame(project_frame, fg_color="transparent")
        download_box = style.entry(
            download_frame, textvariable=self.download_link)
        self.download_button = style.primary_button(
            download_frame, text="Download",
            command=self.download_project, width=100)
        self.download_run_button = style.success_button(
            download_frame, text="Download & Run",
            command=self.download_run_project, width=120)
        self.run_button = style.success_button(
            download_frame, text="Run",
            command=self.run_downloaded_project, width=100)
        self.redownload_button = style.secondary_button(
            download_frame, text="Redownload",
            command=self.download_project, width=110)

        self.project_viewer = ctk.StringVar()
        self.project_link = ctk.StringVar()
        self.username = ctk.StringVar()
        self.userlink = ctk.StringVar()
        self.project_desc = ctk.StringVar()

        info_frame = ctk.CTkFrame(project_frame, fg_color="transparent")
        user_label = ctk.CTkLabel(
            info_frame, text="Made by", text_color=style.MUTED)
        user_link = Hyperlink(
            info_frame, self.userlink, textvariable=self.username)
        project_link = Hyperlink(
            info_frame, self.project_link, textvariable=self.project_viewer)
        description = ctk.CTkLabel(
            info_frame, textvariable=self.project_desc, wraplength=520,
            justify="left", text_color=style.TEXT)
        copyright_label = Hyperlink(
            info_frame, ctk.StringVar(
                value="https://creativecommons.org/licenses/by-sa/2.0/"),
            text="CC BY-SA-2.0")

        header.grid(column=0, row=0, sticky="ew", padx=28, pady=(26, 18))
        content.grid(column=0, row=1, sticky="nsew", padx=28, pady=(0, 28))

        list_frame.grid(column=0, row=0, sticky='NSEW', padx=(0, 14))
        self.listbox.grid(column=0, row=1, sticky='NSEW', pady=(0, 16), padx=16)

        project_frame.grid(column=1, row=0, sticky='NSEW')

        self.thumbnail.grid(column=0, row=0, sticky='NSEW', padx=16, pady=16)

        download_frame.grid(column=0, row=1, sticky='NEW', padx=16)
        download_box.grid(column=0, row=0, sticky='WE', padx=2)
        self.download_button.grid(column=1, row=0, sticky='NWE', padx=2)
        self.download_run_button.grid(
            column=2, row=0, sticky='NWE', padx=2)
        download_frame.columnconfigure(0, weight=1)

        info_frame.grid(column=0, row=2, sticky='NEW', padx=16, pady=16)
        user_label.grid(column=0, row=1, sticky='NW')
        user_link.grid(column=1, row=1, sticky='NW', padx=5)
        copyright_label.grid(column=2, row=1, sticky='NE')
        info_frame.columnconfigure(1, weight=1)

        project_link.grid(column=0, row=2, columnspan=3, sticky='NW', pady=(5, 0))

        description.grid(column=0, row=3, columnspan=3, sticky='NW', pady=5)

        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(1, weight=1)
        project_frame.columnconfigure(0, weight=1)
        project_frame.rowconfigure(0, weight=1)
        content.columnconfigure(0, minsize=260)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Bind events
        self.listbox.bind("<<ListboxSelect>>", self.listbox_changed)
        self.download_link.trace_add('write', self.download_changed)

        # Load examples data
        self.examples = [Example(example) for example in read_examples()]
        self.examples_list.set([example.name for example in self.examples])
        self.example = self.examples[0] if self.examples else None
        if self.examples:
            self.listbox.select_set(0)

    def destroy(self):
        self._thumbnails.shutdown(wait=False, cancel_futures=True)
        super().destroy()

    def download_changed(self, *_):
        """A manually typed URL must not overwrite the selected example."""
        if self.example and self.download_link.get() != self.example.download_link:
            self.thumbnail.configure(image=self._placeholder, text="Custom project URL")
            self.listbox.selection_clear(0, "end")
            for var in (self.username, self.userlink, self.project_desc,
                        self.project_viewer, self.project_link):
                var.set("")
        self.update_action_buttons()

    def listbox_changed(self, _):
        selected = self.listbox.curselection()
        if selected and self.app.mode.get() == "examples":
            self.example = self.examples[selected[0]]
            self.update_project()

    def update_project(self):
        example = self.example
        if example is None:
            self.thumbnail.configure(image=self._placeholder, text="No examples available")
            self.update_action_buttons()
            return
        self.download_link.set(example.download_link)
        self.username.set(example.username)
        self.userlink.set(example.user_link)
        self.project_desc.set(example.description)
        self.project_viewer.set(example.viewer)
        self.project_link.set(example.view_link)
        if self._pending_image:
            self._pending_image.cancel()
            self._pending_image = None
        if example.thumb_image:
            self.thumbnail.configure(image=example.thumb_image, text="")
            return
        self.thumbnail.configure(image=self._placeholder, text="Loading thumbnail…")
        self._pending_image = self._thumbnails.submit(example.fetch_thumbnail)
        self._show_thumbnail(example, self._pending_image)

    def _show_thumbnail(self, example, future):
        if (future is not self._pending_image or example is not self.example
                or self.download_link.get() != example.download_link):
            return
        if not future.done():
            self.after(60, self._show_thumbnail, example, future)
            return
        self._pending_image = None
        image = future.result()
        if image is None:
            self.thumbnail.configure(image=self._placeholder, text="Thumbnail unavailable")
        else:
            example.thumb_image = ctk.CTkImage(light_image=image, size=(400, 300))
            self.thumbnail.configure(image=example.thumb_image, text="")

    def example_output_path(self):
        """Return the persistent output folder for the selected example."""
        if self.example is None:
            return ""

        folder_name = sanitizer.clean_identifier(
            self.example.name, f"project_{self.example.id}")
        return path.join(
            path.expanduser("~"), "sb3topy_examples",
            f"{folder_name}_{self.example.id}")

    def example_is_downloaded(self):
        """Return whether the selected example has a runnable conversion."""
        output_path = self.example_output_path()
        return bool(output_path) and (
            path.isfile(path.join(output_path, "project.py")) and
            path.isdir(path.join(output_path, "engine")) and
            path.isfile(path.join(output_path, "engine", "runtime.py"))
        )

    def update_action_buttons(self):
        """Switch between download and run actions for examples."""
        for button in (
                self.download_button,
                self.download_run_button,
                self.run_button,
                self.redownload_button):
            button.grid_remove()

        if (
                self.example and self.download_link.get() == self.example.download_link and
                self.example_is_downloaded()):
            self.run_button.grid(column=1, row=0, sticky='NWE', padx=2)
            self.redownload_button.grid(column=2, row=0, sticky='NWE', padx=2)
        else:
            self.download_button.grid(column=1, row=0, sticky='NWE', padx=2)
            self.download_run_button.grid(
                column=2, row=0, sticky='NWE', padx=2)

    def _download(self, autorun):
        """Keep example paths, checksums and actions local to this conversion."""
        url = self.download_link.get().strip()
        project_id = project_id_from_url(url)
        if not project_id:
            messagebox.showerror("Invalid project", "Select an example or enter a Scratch URL.",
                                 parent=self.app)
            return
        selected = self.example is not None and project_id == self.example.id
        output_path = (self.example_output_path() if selected else
                       path.join(path.expanduser("~"), "sb3topy_examples", f"project_{project_id}"))
        if self.app.write_config() is False:
            return
        settings = config.snapshot_config().to_dict()
        settings.update(AUTORUN=autorun, PROJECT_PATH="", PROJECT_URL=url,
                        JSON_SHA=self.example.sha256 if selected else None,
                        PARSE_PROJECT=True, COPY_ENGINE=True, OUTPUT_PATH=output_path)
        self.app.run_main(config.ConfigSnapshot(settings))

    def run_downloaded_project(self):
        """Run an example that has already been downloaded and converted."""
        output_path = self.example_output_path()
        if not self.example_is_downloaded():
            self.update_action_buttons()
            return

        packer.launch_project(output_path)

    def download_project(self):
        self._download(False)

    def download_run_project(self):
        self._download(True)

    def switch_to(self):
        if self.example is None or self.download_link.get() in ("", self.example.download_link):
            self.update_project()
        else:
            self.update_action_buttons()


class Hyperlink(ctk.CTkLabel):
    """A label which goes to a webpage when clicked"""

    def __init__(self, parent, url, **kwargs):
        super().__init__(parent, text_color=style.ACCENT, cursor="hand2", **kwargs)
        self.url = url

        self.bind("<Enter>", self.mouse_enter)
        self.bind("<Leave>", self.mouse_leave)
        self.bind("<Button-1>", self.mouse_click)

    def mouse_enter(self, _):
        """Called when the mouse hovers"""
        self.configure(font=("TkDefaultFont", 9, "underline"))

    def mouse_leave(self, _):
        """Called when the mouse stops hovering"""
        self.configure(font=("TkDefaultFont", 9))

    def mouse_click(self, _):
        """Called when the mouse clicks"""
        if self.url.get():
            webbrowser.open(self.url.get())
