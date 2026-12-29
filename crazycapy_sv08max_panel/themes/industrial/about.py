"""Industrial about page with bottom navigation."""

from __future__ import annotations

from ...panel.protocol import TouchEvent, visibility
from ...screens.base import ScreenContext
from ...ui.draw import fill, text_font
from .. import load_theme_palette
from ..dark.about import AboutScreen as DarkAboutScreen
from ..dark.common.style import draw_back_button

P = load_theme_palette("industrial")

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


class AboutScreen(DarkAboutScreen):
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
            _outline(self.panel, _ROW_X, y, _ROW_W, _ROW_H, P["border"])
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
        if not (
            _BACK_RECT[0] <= event.x < _BACK_RECT[0] + _BACK_RECT[2]
            and _BACK_RECT[1] <= event.y < _BACK_RECT[1] + _BACK_RECT[3]
        ):
            return False
        if self._pressed is not None:
            self._redraw_action(self._pressed, False)
        self._pressed = "back"
        self._redraw_action("back", True)
        self._activate("back", ctx)
        return True


def _outline(panel, x: int, y: int, w: int, h: int, color: int) -> None:
    fill(panel, x, y, w, 1, color)
    fill(panel, x, y + h - 1, w, 1, color)
    fill(panel, x, y, 1, h, color)
    fill(panel, x + w - 1, y, 1, h, color)
