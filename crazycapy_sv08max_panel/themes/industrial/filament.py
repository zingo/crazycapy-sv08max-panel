"""Industrial filament pages with bottom navigation."""

from __future__ import annotations

from typing import List, Tuple

from ...panel.protocol import TouchEvent, visibility
from ...screens.base import ScreenContext
from ...ui.draw import fill, text_font
from .. import load_theme_palette
from ..dark.common.style import draw_back_button, outline
from ..dark.filament import FilamentScreen, _draw_action, _long_available
from ..dark.filament import FilamentToolsScreen as DarkFilamentToolsScreen

P = load_theme_palette("industrial")

_BACK_RECT = (8, 8, 66, 26)
_TITLE_RECT = (84, 12, 220, 18)
_INFO_RECT = (8, 44, 464, 32)
_LOAD_RECT = (8, 84, 228, 50)
_UNLOAD_RECT = (244, 84, 228, 50)
_LONG_RECT = (8, 142, 464, 36)
_HINT_RECT = (8, 188, 464, 12)

__all__ = ["FilamentScreen", "FilamentToolsScreen"]


class FilamentToolsScreen(DarkFilamentToolsScreen):
    page = DarkFilamentToolsScreen.page

    def update(self) -> None:
        if self._drawn:
            return
        self._drawn = True
        self._panel.send(visibility("t0", 0))
        fill(self._panel, 0, 0, 480, 272, P["bg"])
        self._sidebar.draw()
        draw_back_button(self._panel, _BACK_RECT, pressed=self._pressed == "back")
        text_font(self._panel, *_TITLE_RECT, "FILAMENT", P["accent"], P["bg"], 2, 0)
        fill(self._panel, 8, 38, 464, 1, P["border"])
        fill(self._panel, *_INFO_RECT, P["panel"])
        outline(self._panel, *_INFO_RECT, P["border"])
        text_font(
            self._panel,
            18,
            53,
            444,
            14,
            "EXTRUDER / LOAD & UNLOAD",
            P["muted"],
            P["panel"],
            1,
            0,
        )
        available = _long_available(self.state)
        for action, rect in (
            ("load", _LOAD_RECT),
            ("unload", _UNLOAD_RECT),
            ("long", _LONG_RECT),
        ):
            _draw_action(
                self._panel,
                rect,
                action,
                self._pressed == action,
                available,
            )
        hint = "BUFFER READY" if available else "LONG UNLOAD NEEDS BUFFER MACRO"
        text_font(self._panel, *_HINT_RECT, hint, P["muted"], P["bg"], 1, 0)

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_back_button(self._panel, _BACK_RECT, pressed=pressed)
            return
        rects = {
            "load": _LOAD_RECT,
            "unload": _UNLOAD_RECT,
            "long": _LONG_RECT,
        }
        rect = rects.get(action)
        if rect is not None:
            _draw_action(
                self._panel,
                rect,
                action,
                pressed,
                _long_available(self.state),
            )

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if self._sidebar.handle_touch(event, ctx):
            return True
        if not event.pressed:
            if self._pressed is not None:
                pressed_action = self._pressed
                self._pressed = None
                self._redraw_action(pressed_action, False)
            return False
        items: List[Tuple[Tuple[int, int, int, int], str]] = [
            (_BACK_RECT, "back"),
            (_LOAD_RECT, "load"),
            (_UNLOAD_RECT, "unload"),
            (_LONG_RECT, "long"),
        ]
        action = next(
            (candidate for rect, candidate in items if _contains(rect, event.x, event.y)),
            None,
        )
        if action is None:
            return False
        self._pressed = action
        self._redraw_action(action, True)
        self._activate(action, ctx)
        return True


def _contains(rect: Tuple[int, int, int, int], x: int, y: int) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height
