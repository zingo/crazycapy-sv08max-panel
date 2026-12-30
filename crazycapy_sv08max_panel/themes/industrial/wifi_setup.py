"""Industrial Wi-Fi list with bottom navigation."""

from __future__ import annotations

import time
from typing import List, Optional

from ...compat.sv08max.pages import Page
from ...network import saved_wifi_connections
from ...panel.protocol import TouchEvent, visibility
from ...screens.base import ScreenContext
from ...ui.draw import fill, text_font
from .. import load_theme_palette, theme_for_package
from ..dark.common.style import draw_back_button, draw_button, outline
from ..dark.wifi_setup import (
    WifiConnectingScreen,
    WifiDialogScreen,
    WifiFailedScreen,
    WifiKeyboardScreen,
    WifiScanningScreen,
    WifiSucceedScreen,
)
from ..dark.wifi_setup import WifiListScreen as DarkWifiListScreen

P = load_theme_palette(theme_for_package(__package__))

_BACK_RECT = (8, 8, 66, 26)
_TITLE_RECT = (84, 12, 220, 18)
_TOGGLE_RECT = (370, 8, 102, 24)
_INFO_RECT = (8, 38, 464, 44)
_PREV_RECT = (8, 86, 34, 22)
_PAGE_RECT = (46, 90, 58, 12)
_NEXT_RECT = (108, 86, 34, 22)
_SCAN_RECT = (384, 86, 88, 22)
_ROW_X = 8
_ROW_W = 464
_ROW_Y0 = 112
_ROW_H = 21
_ROW_STEP = 23
_LONG_PRESS = 0.8

__all__ = [
    "WifiListScreen",
    "WifiDialogScreen",
    "WifiKeyboardScreen",
    "WifiScanningScreen",
    "WifiConnectingScreen",
    "WifiSucceedScreen",
    "WifiFailedScreen",
]


class WifiListScreen(DarkWifiListScreen):
    page = DarkWifiListScreen.page

    def _row_at(self, y: int) -> Optional[int]:
        if y < _ROW_Y0 or y >= _ROW_Y0 + 4 * _ROW_STEP - 2:
            return None
        offset = y - _ROW_Y0
        row = offset // _ROW_STEP
        if offset % _ROW_STEP >= _ROW_H:
            return None
        return row

    def _draw_toggle(self, enabled: bool, pressed: bool) -> None:
        label = "WIFI ON" if enabled else "WIFI OFF"
        draw_button(
            self.panel,
            _TOGGLE_RECT,
            label,
            P["button_bg"],
            P["accent"] if enabled else P["border"],
            P["accent"] if enabled else P["muted"],
            font=2,
            height=14,
            pressed=pressed,
        )

    def _draw_buttons(self) -> None:
        enabled = self.enabled is not False
        page_count = self._page_count()
        prev_enabled = enabled and self.page_index > 0
        next_enabled = enabled and self.page_index < page_count - 1
        draw_button(
            self.panel,
            _PREV_RECT,
            "<",
            P["button_bg"],
            P["accent"] if prev_enabled else P["border"],
            P["accent"] if prev_enabled else P["muted"],
            font=2,
            height=14,
            pressed=self._pressed == "prev",
        )
        text_font(
            self.panel,
            *_PAGE_RECT,
            f"{self.page_index + 1}/{page_count}",
            P["muted"],
            P["bg"],
            1,
            1,
        )
        draw_button(
            self.panel,
            _NEXT_RECT,
            ">",
            P["button_bg"],
            P["accent"] if next_enabled else P["border"],
            P["accent"] if next_enabled else P["muted"],
            font=2,
            height=14,
            pressed=self._pressed == "next",
        )
        draw_button(
            self.panel,
            _SCAN_RECT,
            "SCAN",
            P["button_bg"],
            P["accent"],
            P["accent"],
            font=1,
            height=12,
            pressed=self._pressed == "scan",
        )

    def _draw(
        self,
        scanning: bool = False,
        info_lines: Optional[List[str]] = None,
    ) -> None:
        if info_lines is not None:
            self._info_lines = list(info_lines)
        enabled = self.enabled is not False
        self.page_index = max(0, min(self.page_index, self._page_count() - 1))
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, 480, 272, P["bg"])
        self._sidebar.draw()
        draw_back_button(self.panel, _BACK_RECT, pressed=self._pressed == "back")
        text_font(self.panel, *_TITLE_RECT, "NETWORK", P["accent"], P["bg"], 2, 0)
        self._draw_toggle(enabled, self._pressed == "toggle")
        fill(self.panel, *_INFO_RECT, P["panel"])
        outline(self.panel, *_INFO_RECT, P["border"])
        lines = self._info_lines
        if not lines:
            text_font(
                self.panel,
                14,
                52,
                452,
                12,
                "Reading network status...",
                P["muted"],
                P["panel"],
                1,
                0,
            )
        else:
            for index, line in enumerate(lines[:4]):
                text_font(
                    self.panel,
                    14,
                    41 + index * 10,
                    452,
                    10,
                    line,
                    P["text"] if index < 2 else P["muted"],
                    P["panel"],
                    1,
                    0,
                )
        self._draw_buttons()
        if not enabled:
            text_font(
                self.panel,
                14,
                155,
                452,
                24,
                "Wi-Fi is off",
                P["muted"],
                P["bg"],
                2,
                1,
            )
            return
        if scanning and not self.networks:
            text_font(
                self.panel,
                14,
                155,
                452,
                24,
                "Scanning...",
                P["accent"],
                P["bg"],
                2,
                1,
            )
            return
        if not self.networks:
            text_font(
                self.panel,
                14,
                155,
                452,
                24,
                "No networks found",
                P["muted"],
                P["bg"],
                2,
                1,
            )
            return
        for row in range(4):
            index = self.page_index * 4 + row
            if index >= len(self.networks):
                break
            network = self.networks[index]
            y = _ROW_Y0 + row * _ROW_STEP
            bg = P["panel"]
            border = P["accent"] if network.active else P["border"]
            fill(self.panel, _ROW_X, y, _ROW_W, _ROW_H, bg)
            outline(self.panel, _ROW_X, y, _ROW_W, _ROW_H, border)
            text_font(
                self.panel,
                _ROW_X + 10,
                y + 4,
                280,
                14,
                f"{network.ssid}({network.band})",
                P["accent"] if network.active else P["text"],
                bg,
                2,
                0,
            )
            lock = "LOCK" if network.secure else "OPEN"
            text_font(
                self.panel,
                _ROW_X + 300,
                y + 6,
                _ROW_W - 310,
                10,
                f"{network.signal}%  {lock}",
                P["muted"],
                bg,
                1,
                2,
            )

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_back_button(self.panel, _BACK_RECT, pressed=pressed)
        elif action == "toggle":
            self._draw_toggle(self.enabled is not False, pressed)
        elif action in ("prev", "next", "scan"):
            self._draw_buttons()

    def _open_forget_at(self, x: int, y: int, ctx: ScreenContext) -> None:
        row = self._row_at(y)
        if row is None or not (_ROW_X <= x < _ROW_X + _ROW_W):
            return
        index = self.page_index * 4 + row
        if index >= len(self.networks):
            return
        network = self.networks[index]
        matches = [saved for saved in saved_wifi_connections() if saved.name == network.ssid]
        if not matches:
            self.state.messages.info(f"{network.ssid} is not a saved network", "Wi-Fi")
            return
        saved = next((item for item in matches if item.active), matches[0])
        self.ui.forget_ssid = network.ssid
        self.ui.forget_uuid = saved.uuid
        self.ui.forget_active = saved.active
        self.ui.dialog_mode = "forget"
        ctx.show_page(Page.WIFI_DIALOG)

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if self._sidebar.handle_touch(event, ctx):
            return True
        if not event.pressed:
            if self._pressed is not None:
                action = self._pressed
                self._pressed = None
                self._redraw_action(action, False)
            if self._touch_start:
                elapsed = time.monotonic() - self._touch_start
                x, y = self._touch_x, self._touch_y
                self._touch_start = 0.0
                if elapsed >= _LONG_PRESS:
                    self._open_forget_at(x, y, ctx)
                else:
                    row = self._row_at(y)
                    if row is not None:
                        self._select(row, ctx)
            return True
        for action, rect in (
            ("back", _BACK_RECT),
            ("toggle", _TOGGLE_RECT),
            ("prev", _PREV_RECT),
            ("next", _NEXT_RECT),
            ("scan", _SCAN_RECT),
        ):
            if _contains(rect, event.x, event.y):
                if self._pressed is not None:
                    self._redraw_action(self._pressed, False)
                self._pressed = action
                self._redraw_action(action, True)
                self._activate(action, ctx)
                return True
        row = self._row_at(event.y)
        if row is not None and _ROW_X <= event.x < _ROW_X + _ROW_W:
            index = self.page_index * 4 + row
            if index < len(self.networks):
                self._touch_start = time.monotonic()
                self._touch_x = event.x
                self._touch_y = event.y
                return True
        return False


def _contains(rect: tuple[int, int, int, int], x: int, y: int) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height
