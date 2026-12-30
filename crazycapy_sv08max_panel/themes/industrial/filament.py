"""Industrial filament pages with bottom navigation."""

from __future__ import annotations

from typing import List, Tuple

from ...panel.protocol import visibility
from ...ui.draw import fill, text_font
from .. import load_theme_palette, theme_for_package
from ..dark.common.style import draw_back_button, outline
from ..dark.filament import FilamentScreen, _draw_action, _long_available
from ..dark.filament import FilamentToolsScreen as DarkFilamentToolsScreen
from ..shared.touch import TouchActionMixin

P = load_theme_palette(theme_for_package(__package__))

_BACK_RECT = (8, 8, 66, 26)
_TITLE_RECT = (84, 12, 220, 18)
_INFO_RECT = (8, 44, 464, 32)
_LOAD_RECT = (8, 84, 228, 50)
_UNLOAD_RECT = (244, 84, 228, 50)
_LONG_RECT = (8, 142, 464, 36)
_HINT_RECT = (8, 188, 464, 12)

__all__ = ["FilamentScreen", "FilamentToolsScreen"]


class FilamentToolsScreen(TouchActionMixin, DarkFilamentToolsScreen):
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

    def _touch_items(self) -> List[Tuple[Tuple[int, int, int, int], str]]:
        return [
            (_BACK_RECT, "back"),
            (_LOAD_RECT, "load"),
            (_UNLOAD_RECT, "unload"),
            (_LONG_RECT, "long"),
        ]
