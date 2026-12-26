"""Shared long-press tracking for screen buttons."""

from __future__ import annotations

import asyncio
import time
from typing import Callable, Optional

from ..chamber import LONG_PRESS_SECONDS
from .base import ScreenContext


class LongPress:
    def __init__(
        self,
        on_long: Callable[[ScreenContext], None],
        on_short: Callable[[ScreenContext], None],
    ) -> None:
        self._on_long = on_long
        self._on_short = on_short
        self._started: Optional[float] = None
        self._timer: Optional[asyncio.TimerHandle] = None

    def start(self, ctx: ScreenContext) -> None:
        self.cancel()
        self._started = time.monotonic()
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._timer = loop.call_later(LONG_PRESS_SECONDS, self._fire, ctx)

    def release(self, ctx: ScreenContext) -> bool:
        if self._started is None:
            return False
        elapsed = time.monotonic() - self._started
        self.cancel()
        if elapsed >= LONG_PRESS_SECONDS:
            self._on_long(ctx)
        else:
            self._on_short(ctx)
        return True

    def cancel(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self._started = None

    def _fire(self, ctx: ScreenContext) -> None:
        if self._started is None:
            return
        self._started = None
        self._timer = None
        self._on_long(ctx)
