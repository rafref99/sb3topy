"""
runtime.py

Contains classes used to manage base program functions.
"""


import asyncio
import logging
import random
import time

import pygame as pg

from . import config
from .events import SPRITES
from .render import Display, Render
from .types import Costumes, Pen, Sounds
from .user_input import Inputs
from .util import Events, Util


class Runtime:
    """
    Container for everything needed to run the project

    Attributes:
        clock: pygame.time.Clock

        running: Controls the main loop
    """

    running = False

    def __init__(self, targets):
        # Initialize pygame
        pg.init()

        # Set mixer channels
        if pg.mixer.get_init():
            pg.mixer.set_num_channels(config.AUDIO_CHANNELS)
        else:
            logging.warning("No audio device available. Continuing silently.")

        # Get the loop clock
        self.clock = pg.time.Clock()

        # Initialize base classes
        self.inputs = Inputs()
        self.events = Events()
        self.display = Display()
        self.sprites = Sprites(targets)
        self.render = Render(self.sprites)

        # Create util for project.py
        self.util = Util(self)
        self.sprites.util = self.util

        # Update sprite images
        self.sprites.update(self.display)

        Pen.resize(self.display)

    def quit(self):
        """
        Quit pygame and exit fullscreen to ensure the original display
        resolution is restored to the user's computer.
        """
        if self.display.fullscreen:
            self.display.toggle_fullscreen()
        Costumes._cache.clear()
        Costumes._transform_cache.clear()
        Sounds._cache.clear()
        Sounds._pitch_cache.clear()
        Sounds._all_sounds.clear()
        for target in self.sprites.targets.values():
            target.clones.clear()
        self.sprites.stage._clones.clear()
        pg.quit()

    async def main_loop(self):
        """Run the main loop"""
        # Setup asyncio debug
        asyncio.get_running_loop().slow_callback_duration = 0.49

        try:
            # Start green flag
            self.events.send(self.util, self.sprites, "green_flag")

            # Main loop
            self.running = True
            while self.running:
                # Handle the event queue
                self.handle_events()

                # Allow threads to run
                await self.step_threads()

                # Update targets, draw screen
                self.draw()

                # Limit the frame rate
                if not config.TURBO_MODE:
                    self.clock.tick(config.TARGET_FPS)
                else:
                    self.clock.tick()
        finally:
            await self.shutdown_tasks()

    async def shutdown_tasks(self):
        """Cancel all running Scratch tasks before shutting down pygame."""
        tasks = []

        tasks.extend(self.events.events.values())
        self.events.events.clear()

        for target in self.sprites.all_targets():
            for target_tasks in target._tasks.values():
                tasks.extend(target_tasks)
            target._tasks.clear()

        pending = [task for task in tasks if not task.done()]
        for task in pending:
            task.cancel()

        Sounds.stop_all()

        if pending:
            await asyncio.sleep(0)

    def handle_events(self):
        """Handles the event queue"""
        for event in pg.event.get():
            if event.type == pg.QUIT:
                self.running = False
                break
            if event.type == pg.KEYDOWN:
                self.inputs.e_keydown(self.util, event)
            elif event.type == pg.KEYUP:
                self.inputs.e_keyup(event)
            elif event.type == pg.MOUSEBUTTONDOWN:
                self.inputs.e_mousedown(
                    self.util, self.events, self.sprites, event)
            elif event.type == pg.MOUSEBUTTONUP:
                self.inputs.e_mouseup(self.sprites, event)
            elif event.type == pg.MOUSEMOTION:
                self.inputs.e_mousemotion(self.display, self.sprites, event)
            elif event.type == pg.MOUSEWHEEL:
                self.inputs.e_mousewheel(self.display, self.sprites, event)

            elif event.type == pg.VIDEORESIZE:
                self.display.video_resize(event)
                self.render.dirty_all()

    async def step_threads(self):
        """Run threads for WORK_TIME"""
        dirty = False
        work_timer = time.monotonic()
        work_end = work_timer + config.WORK_TIME
        turbo = config.TURBO_MODE
        
        while (time.monotonic() < work_end) and (turbo or not dirty):
            # Allow targets to run for 1 tick
            await asyncio.sleep(0)

            # Check if any sprites need drawing
            if Costumes.redraw_requested or Pen.dirty:
                dirty = True
                Costumes.redraw_requested = False

    def draw(self):
        """Renders costumes and draws the screen"""
        if (config.SPRITE_RECTS or config.REDRAW_RECTS or
                config.PEN_RECTS or config.DRAW_FPS):
            self.render.request_full_redraw()

        self.sprites.update(self.display)
        self.render.draw(self.display)

        if config.SPRITE_RECTS:
            self.render.draw_sprite_rects(self.display)
        if config.REDRAW_RECTS:
            self.render.draw_redraw_rects(self.display)
        if config.PEN_RECTS:
            self.render.draw_pen_rects(self.display)

        if config.DRAW_FPS:
            self.render.draw_fps(self.display, self.clock)
        if config.DYNAMIC_TITLE:
            self.update_title()

        self.render.flip()

    def update_title(self):
        """Updates the dynamic title"""
        pg.display.set_caption(config.TITLE.format(
            FPS=self.clock.get_fps(),
            TURBO=" turbo" if config.TURBO_MODE else ""
        ))


class Sprites:
    """
    Handles the sprite list

    Attributes:
        targets: A dict of targets and their names, no clones.

        sprites: Pygame sprite group, all sprites but stage

        stage: The stage Target
    """

    def __init__(self, targets):
        self.targets = {}
        self._target_lookup = {}
        self.group = pg.sprite.LayeredDirty()
        self.stage = None
        self.monitors = []
        self.util = None

        # Init Targets, loading assets
        for name, target in targets.items():
            target = target()
            if name == "Stage":
                self.stage = target
            else:
                self.targets[name] = target
                self._target_lookup.setdefault(str(name).casefold(), target)
                self.group.add(target.sprite)

    def __getitem__(self, key):
        if key in self.targets:
            return self.targets[key]
        return self._target_lookup[str(key).casefold()]

    def get_target(self, key, default=None):
        """Return a sprite by exact name, falling back to Scratch menu casing."""
        if key in self.targets:
            return self.targets[key]
        return self._target_lookup.get(str(key).casefold(), default)

    def sprites(self):
        """Returns a iter of pygame sprites, top to bottom"""
        return reversed(self.group.sprites())

    def all_targets(self):
        """Yield stage, sprites, and clones."""
        if self.stage is not None:
            yield self.stage
        for target in self.targets.values():
            yield target
            yield from target.clones

    def update(self, display):
        """Update all targets, including stage and clones"""
        for target in self.targets.values():
            target.update(display)
            for clone in target.clones:
                clone.update(display)
        self.stage.update(display)

        # Update monitors
        for monitor in self.monitors:
            monitor.update(display, self.util)

    def monitors_show(self, m_type, name):
        """Shows a monitor"""
        # Note: 'name' is the cleaned variable name
        for monitor in self.monitors:
            if monitor.kind == m_type and monitor.monitor_name == name:
                monitor.visible = True
                monitor.dirty = 2

    def monitors_hide(self, m_type, name):
        """Hides a monitor"""
        for monitor in self.monitors:
            if monitor.kind == m_type and monitor.monitor_name == name:
                monitor.visible = False
                monitor.dirty = 2

    def monitors_mouse_down(self, display, pos):
        """Give monitors first chance to consume a mouse down."""
        for monitor in reversed(self.monitors):
            handler = getattr(monitor, "handle_mouse_down", None)
            if handler is not None and handler(display, pos):
                return True
        return False

    def monitors_mouse_motion(self, display, pos):
        """Update any active monitor interaction."""
        handled = False
        for monitor in self.monitors:
            handler = getattr(monitor, "handle_mouse_motion", None)
            if handler is not None and handler(display, pos):
                handled = True
        return handled

    def monitors_mouse_up(self):
        """Finish any active monitor interaction."""
        handled = False
        for monitor in self.monitors:
            handler = getattr(monitor, "handle_mouse_up", None)
            if handler is not None and handler():
                handled = True
        return handled

    def monitors_scroll(self, amount, pos):
        """Scroll the topmost list monitor under the pointer."""
        for monitor in reversed(self.monitors):
            handler = getattr(monitor, "handle_scroll", None)
            if handler is not None and handler(amount, pos):
                return True
        return False


def start_program(setup=None):
    """Run the program"""
    logging.basicConfig(level=logging.DEBUG)

    if config.RANDOM_SEED is not None:
        random.seed(config.RANDOM_SEED)

    runtime = None
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        runtime = Runtime(SPRITES)
        if setup is not None:
            setup(runtime.sprites)
        loop.run_until_complete(runtime.main_loop())
    finally:
        pending = [task for task in asyncio.all_tasks(loop) if not task.done()]
        for task in pending:
            task.cancel()
        if pending:
            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        loop.close()
        asyncio.set_event_loop(None)
        if runtime:
            runtime.quit()
