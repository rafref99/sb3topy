import asyncio
import os
from types import SimpleNamespace
from unittest.mock import Mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from engine import config
from engine.types.costumes import Costumes, _SurfaceCache
from engine.types.lists import List
from engine.types.sounds import Sounds
from engine.types.target import Target
from engine.user_input import Inputs


def test_repeated_event_keeps_running_handlers_in_their_original_slots():
    async def scenario():
        gate = asyncio.Event()
        calls = []

        async def quick(_):
            calls.append("quick")

        async def slow(_):
            calls.append("slow")
            await gate.wait()

        target = Target.__new__(Target)
        target._events = {"key": [quick, slow]}
        target._tasks = {}
        original = target.start_event(None, "key", restart=False)
        await asyncio.sleep(0)
        for _ in range(2):
            new = target.start_event(None, "key", restart=False)
            assert len(new) == 1
            assert target._tasks["key"][1] is original[1]
            await asyncio.sleep(0)
        gate.set()
        await asyncio.gather(*target._tasks["key"])
        assert calls == ["quick", "slow", "quick", "quick"]

    asyncio.run(scenario())


def test_cache_eviction_prefers_recently_used_surfaces_and_counts_bytes_once():
    surface = pg.Surface((4, 4), pg.SRCALPHA)
    size = surface.get_pitch() * surface.get_height()
    cache = _SurfaceCache(max_bytes=2 * size)
    for name in ("a", "b"):
        cache.put(name, surface, surface)
    assert cache.get("a")[0] is surface
    cache.put("c", surface, surface)
    assert cache.get("b") is None
    assert cache.size == 2 * size
    cache.put("d", surface, surface.copy())
    assert cache.get("a") is None and cache.get("c") is None
    cache.clear()
    assert cache.size == 0


def test_costume_scale_participates_in_cache_key():
    costumes = Costumes(10, 100, "don't rotate", [])
    display = SimpleNamespace(scale=1)
    first = costumes._transform_cache_key(display, 0)
    costumes.costume["scale"] = 2
    assert first != costumes._transform_cache_key(display, 0)
    costumes.dirty = False
    costumes.switch("random costume")
    assert costumes.dirty and costumes.number == 1


def test_key_release_uses_physical_key_not_shift_state():
    inputs = Inputs()
    inputs.e_keydown(Mock(), SimpleNamespace(key=pg.K_1, unicode="!"))
    assert inputs["!"] and inputs["any"]
    inputs.e_keyup(SimpleNamespace(key=pg.K_1, unicode="1"))
    assert not inputs["!"] and not inputs["any"]


def test_mouse_coordinates_use_custom_stage(monkeypatch):
    monkeypatch.setattr(config, "STAGE_SIZE", (640, 480))
    display = SimpleNamespace(rect=pg.Rect(10, 20, 1280, 960), scale=2)
    inputs = Inputs()
    inputs.e_mousemotion(display, Mock(), SimpleNamespace(pos=(650, 500)))
    assert (inputs.mouse_x, inputs.mouse_y) == (0, 0)


def test_missing_sound_preserves_number_and_master_volume(monkeypatch):
    sounds = Sounds(60, [{"name": "missing", "path": None}])
    monkeypatch.setattr(config, "MASTER_VOLUME", 0.5)
    assert sounds.sounds_list == [None]
    assert sounds._get_volume() == (0.3, 0.3)


def test_list_limit_including_zero_for_unlimited(monkeypatch):
    monkeypatch.setattr(config, "MAX_LIST", 1)
    values = List([])
    values.append("a")
    values.insert(1, "b")
    assert values.list == ["a"]
    monkeypatch.setattr(config, "MAX_LIST", 0)
    values.insert(1, "b")
    assert values.list == ["b", "a"]
