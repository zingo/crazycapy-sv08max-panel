"""Dark canvas System settings page."""

from __future__ import annotations

import time
from typing import Optional, Tuple

from ...compat.sv08max.pages import Page, SystemWidget
from ...moonraker.state import PrinterState
from ...network import wifi_enabled
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.settings import SettingsScreen as StockSettingsScreen
from ...themes import normalize_theme
from ...ui.draw import fill, text_font
from .common.nav import SidebarController, activate_nav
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
    WARNING,
    contains,
    outline,
)

_TILE_XS = (64, 272)
_TILE_YS = (46, 92, 138)
_TILE_W = 200
_TILE_H = 42
_WIFI_REFRESH_SECONDS = 2.0
_JUMP_RECT = (64, 184, 408, 38)
_TITLE_RECT = (66, 12, 360, 18)
_HINT_RECT = (66, 242, 408, 14)


class SettingsScreen(StockSettingsScreen):
    page = Page.SYSTEM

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
        self._wifi_on: Optional[bool] = None
        self._wifi_checked = 0.0

    def reset(self) -> None:
        self._sidebar.reset()
        self._drawn_key = None
        self._pressed = None
        self._wifi_checked = 0.0

    def _wifi_status(self) -> Optional[bool]:
        now = time.monotonic()
        if not self._wifi_checked or (
            now - self._wifi_checked >= _WIFI_REFRESH_SECONDS
        ):
            self._wifi_on = wifi_enabled()
            self._wifi_checked = now
        return self._wifi_on

    def _network_subtitle(self) -> str:
        if self._wifi_on is True:
            return "Wi-Fi: ON"
        if self._wifi_on is False:
            return "Wi-Fi: OFF"
        return "Wi-Fi: unknown"

    def _tiles(self) -> list[Tuple[Tuple[int, int, int, int], str, str, str, bool]]:
        theme = normalize_theme(self.state.ui_theme)
        specs = (
            ("language", "Language", "Panel / TFT language", False),
            ("network", "Network", self._network_subtitle(), False),
            ("theme", "Theme", f"Current: {theme}", False),
            ("chamber", "Chamber", "3D box / sensor display", False),
            ("calibration", "Calibration", "Gantry / PID / Eddy", False),
            ("about", "About", "Versions / updates", False),
        )
        tiles = []
        for index, (action, title, subtitle, warning) in enumerate(specs):
            x = _TILE_XS[index % 2]
            y = _TILE_YS[index // 2]
            tiles.append(
                ((x, y, _TILE_W, _TILE_H), action, title, subtitle, warning)
            )
        tiles.append(
            (_JUMP_RECT, "stock", "Jump to Stock", "Temporary stock UI", True)
        )
        return tiles

    def _tile_for(self, action: str) -> Optional[tuple]:
        for tile in self._tiles():
            if tile[1] == action:
                return tile
        return None

    def _draw_tile(
        self,
        rect: Tuple[int, int, int, int],
        title: str,
        subtitle: str,
        pressed: bool,
        warning: bool,
    ) -> None:
        x, y, w, h = rect
        bg = BUTTON_BG if pressed else PANEL
        border = ACCENT if pressed else (WARNING if warning else BORDER)
        fill(self.panel, x, y, w, h, bg)
        outline(self.panel, x, y, w, h, border)
        title_color = WARNING if warning else (ACCENT if pressed else TEXT)
        text_font(
            self.panel, x + 10, y + 5, w - 20, 18, title,
            title_color, bg, 2, 0,
        )
        text_font(
            self.panel, x + 10, y + 23, w - 20, 12, subtitle,
            MUTED, bg, 1, 0,
        )

    def _draw(self) -> None:
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        self._sidebar.draw()
        text_font(self.panel, *_TITLE_RECT, "SETTINGS", ACCENT, BG, 2, 0)
        fill(self.panel, 64, 36, 408, 1, BORDER)
        for rect, _action, title, subtitle, warning in self._tiles():
            self._draw_tile(rect, title, subtitle, False, warning)
        text_font(
            self.panel, *_HINT_RECT, "SYSTEM / CONFIG", MUTED, BG, 1, 0
        )

    def update(self) -> None:
        wifi_on = self._wifi_status()
        key = (
            normalize_theme(self.state.ui_theme),
            self.state.language,
            wifi_on,
        )
        if key == self._drawn_key:
            return
        self._drawn_key = key
        self._pressed = None
        self._draw()

    def _redraw_action(self, action: str, pressed: bool) -> None:
        tile = self._tile_for(action)
        if tile is None:
            return
        rect, _action, title, subtitle, warning = tile
        self._draw_tile(rect, title, subtitle, pressed, warning)

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "language":
            ctx.show_page(Page.LANGUAGE)
        elif action == "theme":
            ctx.show_page(Page.THEME_SELECT)
        elif action == "chamber":
            ctx.show_page(Page.TEMP_SETUP)
        elif action == "network":
            ctx.show_page(Page.WIFI_LIST)
        elif action == "calibration":
            ctx.show_page(Page.CALIBRATION)
        elif action == "about":
            ctx.show_page(Page.ABOUT)
        elif action == "stock":
            ctx.switch_to_stock()

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        actions: dict[int, str] = {
            SystemWidget.LANGUAGE: "language",
            SystemWidget.RESET: "theme",
            SystemWidget.ABOUT: "about",
            SystemWidget.CALIBRATION: "calibration",
            SystemWidget.STOCK: "stock",
            SystemWidget.MENU_MAIN: "home",
            SystemWidget.MENU_TOOLS: "move",
            SystemWidget.MENU_FILES: "files",
            SystemWidget.MENU_SETTINGS: "settings",
            SystemWidget.MENU_SYSTEM: "settings",
            SystemWidget.MENU_NETWORK: "network",
            SystemWidget.MENU_LEVEL: "calibration",
        }
        action = actions.get(widget)
        if action is None:
            return False
        if action in ("home", "move", "files", "settings"):
            activate_nav(action, ctx)
        else:
            self._activate(action, ctx)
        return True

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
                for rect, candidate, _title, _subtitle, _warning in self._tiles()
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
