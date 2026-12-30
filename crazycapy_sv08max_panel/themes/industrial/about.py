"""Industrial about page with bottom navigation."""

from __future__ import annotations

from ...panel.protocol import visibility
from ...ui.draw import fill, text_font
from .. import load_theme_palette, theme_for_package
from ..dark.about import AboutScreen as DarkAboutScreen
from ..dark.common.style import draw_back_button, outline
from ..shared.touch import TouchActionMixin

P = load_theme_palette(theme_for_package(__package__))

_BACK_RECT = (8, 8, 66, 26)
_TITLE_RECT = (84, 12, 220, 18)
_ROW_X = 8
_ROW_W = 464
_ROW_Y0 = 44
_ROW_H = 26
_ROW_STEP = 30
_CREDIT_RECT = (8, 166, 464, 12)
_NOTE_TITLE_RECT = (8, 178, 464, 16)
_NOTE_RECT = (8, 196, 464, 12)


class AboutScreen(TouchActionMixin, DarkAboutScreen):
    page = DarkAboutScreen.page

    def _draw(self) -> None:
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, 480, 272, P["bg"])
        self._sidebar.draw()
        draw_back_button(self.panel, _BACK_RECT, pressed=self._pressed == "back")
        text_font(self.panel, *_TITLE_RECT, "ABOUT", P["accent"], P["bg"], 2, 0)
        fill(self.panel, 8, 38, 464, 1, P["border"])
        for index, (label, value) in enumerate(self._rows()):
            y = _ROW_Y0 + index * _ROW_STEP
            fill(self.panel, _ROW_X, y, _ROW_W, _ROW_H, P["panel"])
            outline(self.panel, _ROW_X, y, _ROW_W, _ROW_H, P["border"])
            text_font(
                self.panel,
                _ROW_X + 8,
                y + 7,
                150,
                12,
                label,
                P["muted"],
                P["panel"],
                1,
                0,
            )
            text_font(
                self.panel,
                _ROW_X + 170,
                y + 6,
                _ROW_W - 178,
                14,
                value,
                P["text"],
                P["panel"],
                2,
                2,
            )
        text_font(
            self.panel,
            *_CREDIT_RECT,
            "Icons: Bootstrap Icons (MIT)",
            P["muted"],
            P["bg"],
            1,
            0,
        )
        text_font(
            self.panel,
            *_NOTE_TITLE_RECT,
            "UPDATE VIA MAINSAIL / FLUIDD",
            P["accent"],
            P["bg"],
            2,
            0,
        )
        text_font(
            self.panel,
            *_NOTE_RECT,
            "Open the WebUI to update Klipper and this panel.",
            P["muted"],
            P["bg"],
            1,
            0,
        )

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_back_button(self.panel, _BACK_RECT, pressed=pressed)

    def _touch_items(self):
        return [(_BACK_RECT, "back")]
