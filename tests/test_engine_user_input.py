import os
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from engine.user_input import Inputs


class UserInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        pg.display.set_mode((1, 1))

    @classmethod
    def tearDownClass(cls):
        pg.quit()

    def test_mouse_down_refreshes_sprite_before_hit_testing(self):
        sprite = pg.sprite.DirtySprite()
        sprite.visible = True
        sprite.rect = pg.Rect(0, 0, 4, 4)
        sprite.mask = pg.mask.Mask((4, 4), True)

        target = SimpleNamespace(
            costume=SimpleNamespace(effects={}),
        )

        def update(_display, create_mask=False):
            self.assertTrue(create_mask)
            sprite.rect = pg.Rect(20, 20, 4, 4)
            sprite.mask = pg.mask.Mask((4, 4), True)

        target.update = update
        sprite.target = target

        display = SimpleNamespace(rect=pg.Rect(0, 0, 480, 360), scale=1)
        sprites = SimpleNamespace(
            monitors_mouse_down=mock.Mock(return_value=False),
            monitors_mouse_motion=mock.Mock(return_value=False),
            sprites=lambda: iter((sprite,)),
            stage=object(),
        )
        events = SimpleNamespace(send_to=mock.Mock())
        util = SimpleNamespace(display=display)
        event = SimpleNamespace(button=1, pos=(21, 21))

        Inputs().e_mousedown(util, events, sprites, event)

        events.send_to.assert_called_once_with(util, target, "sprite_clicked")

    def test_mouse_down_updates_scratch_mouse_position(self):
        inputs = Inputs()
        display = SimpleNamespace(rect=pg.Rect(10, 20, 960, 720), scale=2)
        stage = object()
        sprites = SimpleNamespace(
            monitors_mouse_down=mock.Mock(return_value=False),
            monitors_mouse_motion=mock.Mock(return_value=False),
            sprites=lambda: iter(()),
            stage=stage,
        )
        events = SimpleNamespace(send_to=mock.Mock())
        util = SimpleNamespace(display=display)
        event = SimpleNamespace(button=1, pos=(510, 340))

        inputs.e_mousedown(util, events, sprites, event)

        self.assertEqual(inputs.mouse_x, 10)
        self.assertEqual(inputs.mouse_y, 20)
        sprites.monitors_mouse_motion.assert_called_once_with(display, event.pos)
        events.send_to.assert_called_once_with(util, stage, "sprite_clicked")


if __name__ == "__main__":
    unittest.main()
