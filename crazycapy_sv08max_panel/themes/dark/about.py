"""Dark canvas About page."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ... import __version__
from ...compat.sv08max.pages import AboutWidget, Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.about import AboutScreen as StockAboutScreen
from ...screens.about import short_version
from ...screens.base import ScreenContext
from ...screens.placeholders import not_implemented
from ...ui.draw import fill, text_font
from .common.nav import SidebarController
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_BG,
    MUTED,
    PANEL,
    SCREEN_H,
    SCREEN_W,
    TEXT,
    contains,
    draw_button,
    outline,
)

_BACK_RECT = (64, 8, 66, 26)
_TITLE_RECT = (138, 12, 320, 18)
_ROW_X = 64
_ROW_W = 408
_ROW_Y0 = 48
_ROW_H = 27
_ROW_STEP = 32
_UPDATE_RECT = (316, 192, 156, 32)
_HINT_RECT = (64, 242, 408, 14)


class AboutScreen(StockAboutScreen):
    page = Page.ABOUT

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state)
        self.panel = panel
        self.state = state
        self.display_page = display_page
        self._sidebar = SidebarController(panel, "settings")
        self._drawn_key: Optional[object] = None
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        self._sidebar.reset()
        self._drawn_key = None
        self._pressed = None

    def _rows(self) -> List[Tuple[str, str]]:
        state = self.state
        if state.demon_version:
            extra_label, extra_value = (
                "Demon Tools", short_version(state.demon_version)
            )
        elif state.moonraker_version:
            extra_label, extra_value = (
                "Moonraker", short_version(state.moonraker_version)
            )
        else:
            extra_label, extra_value = "Extras", "-"
        return [
            ("Current Klipper", short_version(state.klipper_version)),
            ("Latest Klipper", short_version(state.latest_klipper_version)),
            ("Panel", __version__),
            (extra_label, extra_value),
        ]

    def _draw(self) -> None:
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        self._sidebar.draw()
        draw_button(self.panel, _BACK_RECT, "BACK", BUTTON_BG, BORDER, TEXT)
        text_font(self.panel, *_TITLE_RECT, "ABOUT", ACCENT, BG, 2, 0)
        fill(self.panel, 64, 36, 408, 1, BORDER)
        for index, (label, value) in enumerate(self._rows()):
            y = _ROW_Y0 + index * _ROW_STEP
            fill(self.panel, _ROW_X, y, _ROW_W, _ROW_H, PANEL)
            outline(self.panel, _ROW_X, y, _ROW_W, _ROW_H, BORDER)
            text_font(
                self.panel, _ROW_X + 8, y + 7, 150, 13, label,
                MUTED, PANEL, 1, 0,
            )
            text_font(
                self.panel, _ROW_X + 160, y + 6, _ROW_W - 168, 15, value,
                TEXT, PANEL, 2, 2,
            )
        draw_button(
            self.panel, _UPDATE_RECT, "UPDATE TBD",
            BUTTON_BG, BORDER, MUTED, pressed=self._pressed == "update",
        )
        text_font(
            self.panel, *_HINT_RECT,
            "VERSIONS / UPDATE STATUS", MUTED, BG, 1, 0,
        )

    def update(self) -> None:
        state = self.state
        key = (
            state.klipper_version,
            state.latest_klipper_version,
            state.demon_version,
            state.moonraker_version,
        )
        if key == self._drawn_key:
            return
        self._drawn_key = key
        self._pressed = None
        self._draw()

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_button(
                self.panel, _BACK_RECT, "BACK", BUTTON_BG, BORDER, TEXT,
                pressed=pressed,
            )
        elif action == "update":
            draw_button(
                self.panel, _UPDATE_RECT, "UPDATE TBD",
                BUTTON_BG, BORDER, MUTED, pressed=pressed,
            )

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            ctx.show_page(Page.SYSTEM)
        elif action == "update":
            not_implemented(self.state, "TBD Update")

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == AboutWidget.OK:
            self._activate("back", ctx)
            return True
        if widget == AboutWidget.UPDATE:
            self._activate("update", ctx)
            return True
        return False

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
        action = next(
            (
                candidate
                for rect, candidate in (
                    (_BACK_RECT, "back"),
                    (_UPDATE_RECT, "update"),
                )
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

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False
