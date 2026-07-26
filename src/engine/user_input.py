"""
user_input.py

Contains the Inputs class which handles user input.
"""

import pygame as pg

from . import config


class Inputs:
    """
    Handles keyboard and mouse inputs.

    Attributes:
        mouse_x: Mouse x position

        mouse_y: Mouse y position

        mouse_down: Mouse down?
    """

    def __init__(self):
        self.mouse_x = 0
        self.mouse_y = 0
        self.mouse_down = False
        self.f3_down = False

        self.pressed_keys = set()

    def e_keydown(self, util, event):
        """Handles a keydown event"""
        # Get a name for the key
        key = config.KEY_MAP.get(event.key)
        if key is None:
            key = event.__dict__.get('unicode')
            if key is None:
                key = pg.key.name(event.key)
            else:
                key = key.lower()

        # Add the key to the key list
        if not self.pressed_keys:
            self.pressed_keys = {'any'}
        self.pressed_keys.add(key)

        # Send the event to sprites
        util.send_event("key_" + key + "_pressed")
        util.send_event("key_any_pressed")

        # Handle hotkeys
        self.hotkey(util, event)

    def e_keyup(self, event):
        """Handles a keyup event"""
        # Get a name for the key
        key = config.KEY_MAP.get(event.key)
        if key is None:
            key = event.__dict__.get('unicode')
            if key is None:
                key = pg.key.name(event.key)
            else:
                key = key.lower()

        # Remove the key from the key list
        self.pressed_keys.discard(key)
        if len(self.pressed_keys) == 1: # Just any
            self.pressed_keys.clear()

        # Handle hotkeys
        if event.key == pg.K_F3:
            self.f3_down = False

    def e_mousedown(self, util, events, sprites, event):
        """Handles a mouse click"""
        # Pygame includes the current pointer position on button events. Keep
        # Scratch's mouse reporters in sync even when the pointer has not
        # emitted a separate motion event (for example, just after a menu
        # transition places a button underneath it).
        self.e_mousemotion(util.display, sprites, event)

        # Mouse down only for button 1
        if event.button == 1:
            self.mouse_down = True
            if sprites.monitors_mouse_down(util.display, event.pos):
                return

        # Check for a clicked sprite
        point = event.pos
        for sprite in sprites.sprites():
            if not sprite.visible or sprite.target.costume.effects.get('ghost') == 100:
                continue

            # A click can arrive after a script changes a button's costume or
            # position but before the next render pass. Refresh its geometry
            # and mask before calculating the local pixel coordinate. Doing
            # this in the opposite order makes the first click update stale
            # state and the second click perform the actual hit.
            sprite.target.update(util.display, True)
            offset = sprite.rect.topleft
            offset = (point[0] - offset[0], point[1] - offset[1])
            try:
                if sprite.mask.get_at(offset):
                    events.send_to(util, sprite.target, "sprite_clicked")
                    return  # Stop checking
            except IndexError:
                pass
        events.send_to(util, sprites.stage, "sprite_clicked")

    def e_mouseup(self, sprites, event):
        """Handles a mouse up"""
        if event.button == 1:
            self.mouse_down = False
            sprites.monitors_mouse_up()

    def e_mousemotion(self, display, sprites, event):
        """Updates mouse position"""
        xpos, ypos = event.pos
        self.mouse_x = round((xpos - display.rect.x) /
                             display.scale - 240)
        self.mouse_y = round(
            180 - (ypos - display.rect.y)/display.scale)
        sprites.monitors_mouse_motion(display, event.pos)

    def e_mousewheel(self, display, sprites, event):
        """Handles mouse wheel monitor scrolling."""
        sprites.monitors_scroll(event.y, pg.mouse.get_pos())

    def __getitem__(self, key):
        return key.lower() in self.pressed_keys

    def hotkey(self, util, event):
        """Checks for hotkeys with KEYDOWN events"""
        if event.key == pg.K_F10:
            config.TURBO_MODE = not config.TURBO_MODE

        elif event.key == pg.K_F11:
            util.display.toggle_fullscreen()
            util.runtime.render.dirty_all()

        elif event.key == pg.K_ESCAPE:
            if util.display.fullscreen:
                util.display.toggle_fullscreen()
                util.runtime.render.dirty_all()
            else:
                util.runtime.running = False

        elif event.key == pg.K_F3:
            self.f3_down = True

        elif self.f3_down:
            if event.key == pg.K_r:
                config.REDRAW_RECTS = not config.REDRAW_RECTS

            elif event.key == pg.K_s:
                config.SPRITE_RECTS = not config.SPRITE_RECTS

            elif event.key == pg.K_p:
                config.PEN_RECTS = not config.PEN_RECTS

            elif event.key == pg.K_f:
                config.DRAW_FPS = not config.DRAW_FPS
