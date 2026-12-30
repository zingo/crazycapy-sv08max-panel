"""Industrial settings page with bottom navigation."""

from __future__ import annotations

from typing import Tuple

from ...panel.protocol import visibility
from ...ui.draw import fill, text_font
from .. import load_theme_palette, theme_for_package
from ..dark.settings import SettingsScreen as DarkSettingsScreen

P = load_theme_palette(theme_for_package(__package__))

_TILE_XS = (8, 244)
_TILE_YS = (38, 76, 114)
_TILE_W = 228
_TILE_H = 36
_JUMP_RECT = (8, 156, 464, 36)


class SettingsScreen(DarkSettingsScreen):
    page = DarkSettingsScreen.page

    def _tiles(self) -> list[Tuple[Tuple[int, int, int, int], str, str, str, bool]]:
        tiles = []
        for index, (_rect, action, title, subtitle, warning) in enumerate(super()._tiles()):
            if action == "stock":
                rect = _JUMP_RECT
            else:
                rect = (
                    _TILE_XS[index % 2],
                    _TILE_YS[index // 2],
                    _TILE_W,
                    _TILE_H,
                )
            tiles.append((rect, action, title, subtitle, warning))
        return tiles

    def _draw(self) -> None:
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, 480, 272, P["bg"])
        self._sidebar.draw()
        text_font(
            self.panel,
            8,
            10,
            200,
            18,
            "SETTINGS",
            P["accent"],
            P["bg"],
            2,
            0,
        )
        text_font(
            self.panel,
            280,
            14,
            192,
            10,
            "SYSTEM / CONFIG",
            P["muted"],
            P["bg"],
            1,
            2,
        )
        fill(self.panel, 8, 34, 464, 1, P["border"])
        for rect, _action, title, subtitle, warning in self._tiles():
            self._draw_tile(rect, title, subtitle, False, warning)
