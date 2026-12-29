"""Small shared helper for pressed-action canvas screens."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ...panel.protocol import TouchEvent
from ...screens.base import ScreenContext
from .custom_common import contains

Rect = Tuple[int, int, int, int]


class TouchActionMixin:
    _pressed: Optional[str]

    def _touch_items(self) -> List[Tuple[Rect, str]]:
        raise NotImplementedError

    def _redraw_action(self, action: str, pressed: bool) -> None:
        raise NotImplementedError

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        raise NotImplementedError

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        sidebar = getattr(self, "_sidebar", None)
        if sidebar is not None and sidebar.handle_touch(event, ctx):
            return True
        if not event.pressed:
            if self._pressed is not None:
                pressed = self._pressed
                self._pressed = None
                self._redraw_action(pressed, False)
            return False
        action = next(
            (
                candidate
                for rect, candidate in self._touch_items()
                if contains(rect, event.x, event.y)
            ),
            None,
        )
        if action is None:
            return False
        if self._pressed is not None:
            self._redraw_action(self._pressed, False)
        self._pressed = action
        self._redraw_action(action, True)
        self._activate(action, ctx)
        return True
