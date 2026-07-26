"""
util.py

Contains the several classes, such as Util, which contains helper
functions primarily used in project.py.
"""

import asyncio
import logging
import time
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Union

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from .runtime import Runtime, Sprites
    from .types import Target


class Util:
    """
    Wrapper between runtime and project.py. Contains useful objects and
    functions to interface with project.py where needed.

    Attributes:
        timer: Handles the Timer.

        inputs: Handles keyboard/mouse input.

        sprites: Provides sprite lookup and stage.

        display: Used to get display info.

        events: Used to send events to sprites.

        runtime: The current Runtime instance.

        counter: Used for the hidden counter blocks.
    """

    def __init__(self, runtime: 'Runtime'):
        self.timer = Timer()
        self.inputs = runtime.inputs
        self.sprites = runtime.sprites
        self.display = runtime.display
        self.events = runtime.events
        self.runtime = runtime
        self.answer: str = ""
        self.counter: int = 0

    def send_event(self, event: str, restart: bool = False):
        """Send an event"""
        self.events.send(self, self.sprites, event, restart)

    async def send_wait(self, event: str, restart: bool = False):
        """Send an event"""
        await self.events.send_wait(self, self.sprites, event, restart)

    def send_broadcast(self, event: str):
        """Sends a broadcast"""
        return self.events.broadcast(self, self.sprites, event)

    async def send_broadcast_wait(self, event: str):
        """Sends a broadcast"""
        await self.events.broadcast_wait(self, self.sprites, event)

    def stop_all(self):
        """Ends execution of the main loop"""
        logger.info("Stopping project.")
        self.runtime.running = False

    def ask(self, prompt: str):
        """Asks for input on the console"""
        self.answer = input(prompt)


class Timer:
    """
    Handles a timer using time.monotonic

    TODO Make timer like a property with __get__
    """

    def __init__(self):
        self._timer: float = time.monotonic()

    def __call__(self) -> float:
        return time.monotonic() - self._timer

    def reset(self):
        """Reset the timer"""
        self._timer = time.monotonic()


class Events:
    """
    Contains useful functions for sending events

    Attributes:
        events: A dict containing a task representing the gathered
            tasks called by an event. See _send. {event_name: task}
    """

    def __init__(self):
        self.events: Dict[str, asyncio.Task] = {}

    def _send(
            self,
            util: 'Util',
            sprites: 'Sprites',
            event: str,
            restart: bool,
            eager_start: bool = False) -> asyncio.Task:
        """
        Creates a tasks for every couroutine tied to an event, and
        creates a parent task waiting for each of the child tasks to
        finish.

        When an event is restarted, both the child tasks and the parent
        tasks are cancelled. Although the parent task would eventually
        return if just the children were cancelled, there is a delay
        which makes it necesary to cancel the parent as well.

        Because the parent task can be cancelled, it is necesary to
        wrap awaits for the parent in a try except block to catch the
        cancellation.
        """
        if restart:
            # If a parent is in self.events, cancel it
            task = self.events.pop(event, None)
            if task is not None:
                task.cancel()

                # Backwards compatibility hack
                # Used instead of the Python 3.9 cancel msg
                setattr(task, 'was_restarted', True)

        # Get a list of child tasks to runs
        tasks: List[asyncio.Task] = []
        for sprite in sprites.sprites():
            if eager_start:
                tasks.extend(sprite.target.start_event(
                    util, event, restart, eager_start=True))
            else:
                tasks.extend(sprite.target.start_event(util, event, restart))
        if eager_start:
            tasks.extend(sprites.stage.start_event(
                util, event, restart, eager_start=True))
        else:
            tasks.extend(sprites.stage.start_event(util, event, restart))

        # Save and return the parent task
        task = asyncio.create_task(self._handle_tasks(tasks))
        self.events[event] = task
        task.add_done_callback(
            lambda done_task, event_name=event: self._discard_event_task(event_name, done_task))
        return task

    def _discard_event_task(self, event: str, task: asyncio.Task):
        """Remove a completed parent task if it is still current."""
        if self.events.get(event) is task:
            self.events.pop(event, None)

    def send(self, util: 'Util', sprites: 'Sprites', event: str, restart: bool = False):
        """Starts an event for all sprites. Cannot be awaited."""
        self._send(util, sprites, event, restart)

    async def send_wait(
            self,
            util: 'Util',
            sprites: 'Sprites',
            event: str,
            restart: bool,
            eager_start: bool = False):
        """Starts an event for all sprites. Should be awaited."""
        # Get the task
        task = self._send(
            util, sprites, event, restart, eager_start=eager_start)

        # Wait for it, but catch if it is cancelled
        try:
            await task
        except asyncio.CancelledError:
            # Verify the task was cancelled and not this function
            if not hasattr(task, "was_restarted"):
                raise

    def send_to(self, util: 'Util', target: 'Target', event: str) -> asyncio.Task:
        """Starts an event for a single target"""
        tasks = target.start_event(util, event)
        return asyncio.create_task(self._handle_tasks(tasks))

    async def _handle_tasks(self, tasks: List[asyncio.Task]):
        """Waits on a list of tasks and catches any errors"""
        # Handle an empty list
        if not tasks:
            return

        done, pending = await asyncio.wait(
            tasks, return_when=asyncio.FIRST_EXCEPTION)

        # Handle any errors
        should_cancel_pending = False
        for task in done:
            try:
                task.result()
            except asyncio.CancelledError:
                pass
            except Exception:  # pylint: disable=broad-except
                logging.exception("Error in gathered task '%s'", task)
                should_cancel_pending = True

        if should_cancel_pending:
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)

    def broadcast(self, util: 'Util', sprites: 'Sprites', event: str):
        """Parses a broadcast name and sends it. Not awaitable."""
        event_name = 'broadcast_' + event.lower()
        self._send(util, sprites, event_name, True)

    async def broadcast_wait(self, util: 'Util', sprites: 'Sprites', event: str):
        """Parses a broadcast name and sends it. Awaitable."""
        event_name = 'broadcast_' + event.lower()
        # Scratch starts broadcast-and-wait receivers in the current
        # scheduler step. Starting them eagerly prevents already queued
        # scripts from advancing shared state before a receiver gets its
        # first turn.
        await self.send_wait(
            util, sprites, event_name, True, eager_start=True)
