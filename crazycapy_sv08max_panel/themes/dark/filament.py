"""Dark canvas filament load/unload pages."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ...compat.sv08max.pages import Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.filament import (
    FilamentScreen as StockFilamentScreen,
)
from ...screens.filament import (
    FilamentToolsScreen as StockFilamentToolsScreen,
)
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

_ACTION_LABELS = {
    "load": "LOAD",
    "unload": "UNLOAD",
    "long": "LONG UNLOAD",
}
_ACTION_WIDGETS = {"load": 5, "unload": 6, "long": 7}

_BACK_RECT = (8, 10, 70, 28)
_TITLE_RECT = (88, 15, 200, 18)
_LOAD_RECT = (24, 100, 136, 58)
_UNLOAD_RECT = (172, 100, 136, 58)
_LONG_RECT = (320, 100, 136, 58)

_TOOLS_BACK_RECT = (64, 8, 66, 26)
_TOOLS_LOAD_RECT = (64, 100, 196, 60)
_TOOLS_UNLOAD_RECT = (276, 100, 196, 60)
_TOOLS_LONG_RECT = (64, 174, 408, 48)
_TOOLS_INFO_RECT = (64, 44, 408, 38)
_TOOLS_TITLE_RECT = (138, 12, 320, 18)
_TOOLS_HINT_RECT = (66, 242, 408, 14)


def _long_available(state: PrinterState | None) -> bool:
    return state is None or state.has_long_unload


def _draw_action(
    panel: Panel,
    rect: Tuple[int, int, int, int],
    action: str,
    pressed: bool,
    available: bool,
) -> None:
    label = _ACTION_LABELS[action]
    if action == "long" and not available:
        border, color = BORDER, MUTED
    elif action in ("load", "long"):
        border, color = ACCENT, ACCENT
    else:
        border, color = BORDER, TEXT
    draw_button(
        panel,
        rect,
        label,
        BUTTON_BG,
        border,
        color,
        font=2,
        height=18,
        pressed=pressed,
    )


class FilamentScreen(StockFilamentScreen):
    page = Page.PRINT_FILAMENT

    def __init__(
        self,
        panel: Panel,
        state: PrinterState | None = None,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state)
        self._panel = panel
        self.display_page = display_page
        self._drawn = False
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        self._drawn = False
        self._pressed = None

    def update(self) -> None:
        if self._drawn:
            return
        self._drawn = True
        self._panel.send(visibility("t0", 0))
        fill(self._panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        draw_button(
            self._panel,
            _BACK_RECT,
            "BACK",
            BUTTON_BG,
            BORDER,
            TEXT,
            font=1,
            height=12,
            pressed=self._pressed == "back",
        )
        text_font(
            self._panel, *_TITLE_RECT, "FILAMENT", ACCENT, BG, 2, 0
        )
        fill(self._panel, 8, 42, 464, 1, BORDER)
        text_font(
            self._panel,
            24,
            64,
            432,
            16,
            "FILAMENT LOAD / UNLOAD",
            MUTED,
            BG,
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

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_button(
                self._panel,
                _BACK_RECT,
                "BACK",
                BUTTON_BG,
                BORDER,
                TEXT,
                font=1,
                height=12,
                pressed=pressed,
            )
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

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            self.handle_component(8, ctx)
        else:
            self.handle_component(_ACTION_WIDGETS[action], ctx)

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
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
            (
                candidate
                for rect, candidate in items
                if contains(rect, event.x, event.y)
            ),
            None,
        )
        if action is None:
            return False
        self._pressed = action
        self._redraw_action(action, True)
        self._activate(action, ctx)
        return True

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False


class FilamentToolsScreen(StockFilamentToolsScreen):
    page = Page.FILAMENT

    def __init__(
        self,
        panel: Panel,
        state: PrinterState | None = None,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state)
        self._panel = panel
        self.display_page = display_page
        self._sidebar = SidebarController(panel, "move")
        self._drawn = False
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        self._sidebar.reset()
        self._drawn = False
        self._pressed = None

    def update(self) -> None:
        if self._drawn:
            return
        self._drawn = True
        self._panel.send(visibility("t0", 0))
        fill(self._panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        self._sidebar.draw()
        draw_button(
            self._panel,
            _TOOLS_BACK_RECT,
            "BACK",
            BUTTON_BG,
            BORDER,
            TEXT,
            pressed=self._pressed == "back",
        )
        text_font(
            self._panel, *_TOOLS_TITLE_RECT, "FILAMENT", ACCENT, BG, 2, 0
        )
        fill(self._panel, 64, 36, 408, 1, BORDER)
        fill(self._panel, *_TOOLS_INFO_RECT, PANEL)
        outline(self._panel, *_TOOLS_INFO_RECT, BORDER)
        text_font(
            self._panel,
            74,
            54,
            388,
            16,
            "EXTRUDER / LOAD & UNLOAD",
            MUTED,
            PANEL,
            1,
            0,
        )
        available = _long_available(self.state)
        for action, rect in (
            ("load", _TOOLS_LOAD_RECT),
            ("unload", _TOOLS_UNLOAD_RECT),
            ("long", _TOOLS_LONG_RECT),
        ):
            _draw_action(
                self._panel,
                rect,
                action,
                self._pressed == action,
                available,
            )
        hint = (
            "BUFFER READY"
            if available
            else "LONG UNLOAD NEEDS BUFFER MACRO"
        )
        text_font(
            self._panel, *_TOOLS_HINT_RECT, hint, MUTED, BG, 1, 0
        )

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_button(
                self._panel,
                _TOOLS_BACK_RECT,
                "BACK",
                BUTTON_BG,
                BORDER,
                TEXT,
                pressed=pressed,
            )
            return
        rects: Dict[str, Tuple[int, int, int, int]] = {
            "load": _TOOLS_LOAD_RECT,
            "unload": _TOOLS_UNLOAD_RECT,
            "long": _TOOLS_LONG_RECT,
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

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            ctx.show_page(Page.MOVE)
            return
        self.handle_component(_ACTION_WIDGETS[action], ctx)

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
            (_TOOLS_BACK_RECT, "back"),
            (_TOOLS_LOAD_RECT, "load"),
            (_TOOLS_UNLOAD_RECT, "unload"),
            (_TOOLS_LONG_RECT, "long"),
        ]
        action = next(
            (
                candidate
                for rect, candidate in items
                if contains(rect, event.x, event.y)
            ),
            None,
        )
        if action is None:
            return False
        self._pressed = action
        self._redraw_action(action, True)
        self._activate(action, ctx)
        return True

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False
