"""Industrial language page with bottom navigation."""

from __future__ import annotations

from typing import List, Tuple

from ...panel.protocol import visibility
from ...ui.draw import fill, text_font
from .. import load_theme_palette, theme_for_package
from ..dark.common.style import draw_back_button
from ..dark.language import _LANGUAGES
from ..dark.language import LanguageScreen as DarkLanguageScreen
from ..shared.touch import TouchActionMixin

P = load_theme_palette(theme_for_package(__package__))

_BACK_RECT = (8, 8, 66, 26)
_TITLE_RECT = (84, 12, 180, 18)
_CURRENT_RECT = (260, 15, 212, 12)
_TILE_XS = (8, 244)
_TILE_YS = (44, 82, 120, 158)
_TILE_W = 228
_TILE_H = 32
_NOTE_RECT = (8, 194, 464, 12)


class LanguageScreen(TouchActionMixin, DarkLanguageScreen):
    page = DarkLanguageScreen.page

    def _tiles(self) -> List[Tuple[Tuple[int, int, int, int], str, str]]:
        tiles = []
        for index, (code, label) in enumerate(_LANGUAGES):
            x = _TILE_XS[index % 2]
            y = _TILE_YS[index // 2]
            tiles.append(((x, y, _TILE_W, _TILE_H), code, label))
        return tiles

    def _touch_items(self) -> List[Tuple[Tuple[int, int, int, int], str]]:
        items: List[Tuple[Tuple[int, int, int, int], str]] = [(_BACK_RECT, "back")]
        items.extend((rect, code) for rect, code, _label in self._tiles())
        return items

    def _draw(self) -> None:
        current = self.state.language or "en"
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, 480, 272, P["bg"])
        self._sidebar.draw()
        draw_back_button(self.panel, _BACK_RECT, pressed=self._pressed == "back")
        text_font(self.panel, *_TITLE_RECT, "LANGUAGE", P["accent"], P["bg"], 2, 0)
        text_font(
            self.panel,
            *_CURRENT_RECT,
            f"CURRENT: {current.upper()}",
            P["muted"],
            P["bg"],
            1,
            2,
        )
        fill(self.panel, 8, 38, 464, 1, P["border"])
        for rect, code, label in self._tiles():
            self._draw_tile(rect, label, code == current, False)
        text_font(
            self.panel,
            *_NOTE_RECT,
            "NOTE: LANGUAGE APPLIES TO STOCK THEME ONLY",
            P["warning"],
            P["bg"],
            1,
            0,
        )

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_back_button(self.panel, _BACK_RECT, pressed=pressed)
            return
        for rect, code, label in self._tiles():
            if code == action:
                self._draw_tile(
                    rect,
                    label,
                    code == (self.state.language or "en"),
                    pressed,
                )
                return
