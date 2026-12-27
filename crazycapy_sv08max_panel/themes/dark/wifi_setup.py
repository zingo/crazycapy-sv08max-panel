"""Dark canvas Wi-Fi setup pages."""

from __future__ import annotations

import time
from typing import Dict, List, Optional, Tuple

from ...compat.sv08max.pages import (
    Page,
    WifiDialogWidget,
    WifiFailedWidget,
    WifiKeyboardWidget,
    WifiSucceedWidget,
)
from ...moonraker.state import PrinterState
from ...network import saved_wifi_connections
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens import wifi_setup as stock_wifi
from ...screens.base import ScreenContext
from ...screens.wifi_setup import (
    NetworkUi,
)
from ...screens.wifi_setup import (
    WifiDialogScreen as StockWifiDialogScreen,
)
from ...screens.wifi_setup import (
    WifiFailedScreen as StockWifiFailedScreen,
)
from ...screens.wifi_setup import (
    WifiKeyboardScreen as StockWifiKeyboardScreen,
)
from ...screens.wifi_setup import (
    WifiListScreen as StockWifiListScreen,
)
from ...screens.wifi_setup import (
    WifiSucceedScreen as StockWifiSucceedScreen,
)
from ...ui.draw import fill, text_font
from .common.dialogs import (
    BUTTON_LEFT,
    BUTTON_ONE,
    BUTTON_RIGHT,
    DialogButton,
    DialogScreen,
    StatusScreen,
    draw_dialog_button,
    draw_dialog_chrome,
    draw_dialog_message,
    draw_status_page,
)
from .common.nav import SidebarController
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    MUTED,
    PANEL,
    SCREEN_H,
    SCREEN_W,
    STOP_BORDER,
    TEXT,
    contains,
    draw_button,
    outline,
)

_BACK_RECT = (64, 8, 66, 26)
_TITLE_RECT = (138, 12, 220, 18)
_TOGGLE_RECT = (370, 8, 102, 24)
_INFO_RECT = (64, 36, 408, 52)
_PREV_RECT = (64, 94, 36, 24)
_PAGE_RECT = (104, 100, 82, 12)
_NEXT_RECT = (190, 94, 36, 24)
_SCAN_RECT = (376, 94, 96, 24)
_ROW_X = 64
_ROW_W = 408
_ROW_Y0 = 124
_ROW_H = 32
_ROW_STEP = 34
_LONG_PRESS = 0.8

_KEY_X0 = 4
_KEY_STEP = 47
_KEY_W = 44
_KEY_H = 26
_KEY_YS = (102, 130, 158, 186)
_CANCEL_RECT = (16, 224, 90, 32)
_CLEAR_RECT = (112, 224, 90, 32)
_SPACE_RECT = (208, 224, 90, 32)
_CONNECT_RECT = (306, 224, 158, 32)
_INPUT_RECT = (10, 68, 460, 28)

_LETTER_ROWS = (
    ("q", "w", "e", "r", "t", "y", "u", "i", "o", "p"),
    ("a", "s", "d", "f", "g", "h", "j", "k", "l", "'"),
    ("shift", "z", "x", "c", "v", "b", "n", "m", "-", "_"),
    ("mode", ".", "@", ",", "!", "?", "~", "|", "/", "del"),
)
_SYMBOL_ROWS = (
    ("1", "2", "3", "4", "5", "6", "7", "8", "9", "0"),
    ("!", "@", "#", "$", "%", "^", "&", "*", "(", ")"),
    ("+", "=", "[", "]", "{", "}", "~", "|", "<", ">"),
    ("mode", "-", "_", ".", ",", ":", ";", "?", "/", "del"),
)


def _nearest_row(y: int) -> Optional[int]:
    if y < _ROW_Y0 or y >= _ROW_Y0 + 4 * _ROW_STEP - 2:
        return None
    offset = y - _ROW_Y0
    row = offset // _ROW_STEP
    if offset % _ROW_STEP >= _ROW_H:
        return None
    return row


class WifiListScreen(StockWifiListScreen):
    page = Page.WIFI_LIST

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        ui: NetworkUi,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state, ui)
        self.panel = panel
        self.state = state
        self.ui = ui
        self.display_page = display_page
        self._sidebar = SidebarController(panel, "settings")
        self._pressed: Optional[str] = None
        self._touch_x = 0
        self._touch_y = 0
        self._drawn_key: Optional[object] = None
        self._info_lines: List[str] = []

    def reset(self) -> None:
        super().reset()
        self._sidebar.reset()
        self._pressed = None
        self._touch_start = 0.0
        self._touch_x = 0
        self._touch_y = 0
        self._suppress_next_click = False
        self._drawn_key = None

    def _content_key(self, info_lines: List[str]) -> object:
        enabled = self.enabled is not False
        page_count = self._page_count()
        page_index = max(0, min(self.page_index, page_count - 1))
        networks = tuple(
            (
                network.ssid,
                network.signal,
                network.frequency,
                network.secure,
                network.active,
            )
            for network in self.networks
        )
        return enabled, page_index, networks, tuple(info_lines)

    def update(self) -> None:
        now = time.monotonic()
        if now - self._last_refresh < 2.0 and self._last_refresh:
            return
        self._last_refresh = now
        if self._drawn_key is None:
            self._draw(
                scanning=not self.networks and self.enabled is not False
            )
        self._refresh()
        info_lines = stock_wifi.network_info_lines()
        key = self._content_key(info_lines)
        if key != self._drawn_key:
            self._drawn_key = key
            self._draw(info_lines=info_lines)

    def _row_at(self, y: int) -> Optional[int]:
        return _nearest_row(y)

    def _draw_toggle(self, enabled: bool, pressed: bool) -> None:
        label = "WIFI ON" if enabled else "WIFI OFF"
        draw_button(
            self.panel,
            _TOGGLE_RECT,
            label,
            BUTTON_BG,
            ACCENT if enabled else BORDER,
            ACCENT if enabled else MUTED,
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
            self.panel, _PREV_RECT, "<", BUTTON_BG,
            ACCENT if prev_enabled else BORDER,
            ACCENT if prev_enabled else MUTED,
            font=2, height=14, pressed=self._pressed == "prev",
        )
        text_font(
            self.panel, *_PAGE_RECT,
            f"{self.page_index + 1}/{page_count}",
            MUTED, BG, 1, 1,
        )
        draw_button(
            self.panel, _NEXT_RECT, ">", BUTTON_BG,
            ACCENT if next_enabled else BORDER,
            ACCENT if next_enabled else MUTED,
            font=2, height=14, pressed=self._pressed == "next",
        )
        draw_button(
            self.panel, _SCAN_RECT, "SCAN", BUTTON_BG, ACCENT, ACCENT,
            font=1, height=12, pressed=self._pressed == "scan",
        )

    def _draw(
        self,
        scanning: bool = False,
        info_lines: Optional[List[str]] = None,
    ) -> None:
        if info_lines is not None:
            self._info_lines = list(info_lines)
        enabled = self.enabled is not False
        self.page_index = max(
            0, min(self.page_index, self._page_count() - 1)
        )
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        self._sidebar.draw()
        draw_button(
            self.panel,
            _BACK_RECT,
            "BACK",
            BUTTON_BG,
            BORDER,
            TEXT,
            pressed=self._pressed == "back",
        )
        text_font(self.panel, *_TITLE_RECT, "NETWORK", ACCENT, BG, 2, 0)
        self._draw_toggle(enabled, self._pressed == "toggle")
        fill(self.panel, *_INFO_RECT, PANEL)
        outline(self.panel, *_INFO_RECT, BORDER)
        lines = self._info_lines
        if not lines:
            text_font(
                self.panel, 70, 56, 396, 12, "Reading network status...",
                MUTED, PANEL, 1, 0,
            )
        else:
            for index, line in enumerate(lines[:4]):
                text_font(
                    self.panel, 70, 40 + index * 12, 396, 12, line,
                    TEXT if index < 2 else MUTED, PANEL, 1, 0,
                )
        self._draw_buttons()
        if not enabled:
            text_font(
                self.panel, 70, 190, 396, 24, "Wi-Fi is off",
                MUTED, BG, 2, 1,
            )
            return
        if scanning and not self.networks:
            text_font(
                self.panel, 70, 190, 396, 24, "Scanning...",
                ACCENT, BG, 2, 1,
            )
            return
        if not self.networks:
            text_font(
                self.panel, 70, 190, 396, 24, "No networks found",
                MUTED, BG, 2, 1,
            )
            return
        for row in range(4):
            index = self.page_index * 4 + row
            if index >= len(self.networks):
                break
            network = self.networks[index]
            y = _ROW_Y0 + row * _ROW_STEP
            bg = PANEL
            border = ACCENT if network.active else BORDER
            fill(self.panel, _ROW_X, y, _ROW_W, _ROW_H, bg)
            outline(self.panel, _ROW_X, y, _ROW_W, _ROW_H, border)
            text_font(
                self.panel, _ROW_X + 10, y + 8, 250, 16,
                f"{network.ssid}({network.band})",
                ACCENT if network.active else TEXT, bg, 2, 0,
            )
            lock = "LOCK" if network.secure else "OPEN"
            text_font(
                self.panel, _ROW_X + 264, y + 10, _ROW_W - 274, 12,
                f"{network.signal}%  {lock}", MUTED, bg, 1, 2,
            )

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_button(
                self.panel,
                _BACK_RECT,
                "BACK",
                BUTTON_BG,
                BORDER,
                TEXT,
                pressed=pressed,
            )
        elif action == "toggle":
            self._draw_toggle(self.enabled is not False, pressed)
        elif action in ("prev", "next", "scan"):
            self._draw_buttons()

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            ctx.show_page(Page.SYSTEM)
        elif action == "toggle":
            self._toggle_wifi()
        elif action == "prev":
            if self.page_index > 0:
                self.page_index -= 1
                self._draw()
                self._drawn_key = self._content_key(self._info_lines)
        elif action == "next":
            if self.page_index < self._page_count() - 1:
                self.page_index += 1
                self._draw()
                self._drawn_key = self._content_key(self._info_lines)
        elif action == "scan":
            self._scan(ctx)

    def _open_forget_at(
        self, x: int, y: int, ctx: ScreenContext
    ) -> None:
        row = self._row_at(y)
        if row is None or not (_ROW_X <= x < _ROW_X + _ROW_W):
            return
        index = self.page_index * 4 + row
        if index >= len(self.networks):
            return
        network = self.networks[index]
        matches = [
            saved
            for saved in saved_wifi_connections()
            if saved.name == network.ssid
        ]
        if not matches:
            self.state.messages.info(
                f"{network.ssid} is not a saved network", "Wi-Fi"
            )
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
            if contains(rect, event.x, event.y):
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

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False


class WifiDialogScreen(StockWifiDialogScreen):
    page = Page.WIFI_DIALOG

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        ui: NetworkUi,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state, ui)
        self.panel = panel
        self.state = state
        self.ui = ui
        self.display_page = display_page
        self._drawn = False
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        self._drawn = False
        self._pressed = None

    def _spec(
        self,
    ) -> Tuple[
        str,
        int,
        int,
        List[Tuple[str, Tuple[int, int, int, int], str, bool, bool]],
    ]:
        if self.ui.dialog_mode == "info":
            return (
                "NETWORK", ACCENT, ACCENT,
                [
                    ("left", BUTTON_LEFT, "BACK", False, False),
                    ("right", BUTTON_RIGHT, "SETUP", True, False),
                ],
            )
        return (
            "FORGET WI-FI?", STOP_BORDER, STOP_BORDER,
            [
                ("left", BUTTON_LEFT, "CANCEL", False, False),
                ("right", BUTTON_RIGHT, "FORGET", False, True),
            ],
        )

    def _draw(self) -> None:
        title, accent, border, buttons = self._spec()
        self.panel.send(visibility("t0", 0))
        draw_dialog_chrome(
            self.panel, title, accent=accent, border=border
        )
        if self.ui.dialog_mode == "info":
            message = "\n".join(stock_wifi.network_info_lines())
        else:
            lines = ["Forget saved Wi-Fi?", self.ui.forget_ssid]
            if self.ui.forget_active:
                lines.append("Current Wi-Fi: this will disconnect it.")
            lines.append("NetworkManager profile will be deleted.")
            message = "\n".join(lines)
        draw_dialog_message(self.panel, message, y=64, wrap=54)
        for action, rect, label, primary, danger in buttons:
            draw_dialog_button(
                self.panel,
                rect,
                label,
                primary=primary,
                danger=danger,
                accent=accent,
                pressed=self._pressed == action,
            )

    def update(self) -> None:
        if self._drawn:
            return
        self._drawn = True
        self._draw()

    def _redraw_action(self, action: str, pressed: bool) -> None:
        _title, accent, _border, buttons = self._spec()
        for candidate, rect, label, primary, danger in buttons:
            if candidate == action:
                draw_dialog_button(
                    self.panel,
                    rect,
                    label,
                    primary=primary,
                    danger=danger,
                    accent=accent,
                    pressed=pressed,
                )
                return

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if self.ui.dialog_mode == "info":
            widget = (
                WifiDialogWidget.BUTTON_1
                if action == "left"
                else WifiDialogWidget.BUTTON_2
            )
        else:
            widget = (
                WifiDialogWidget.BUTTON_2
                if action == "left"
                else WifiDialogWidget.BUTTON_1
            )
        self.handle_component(widget, ctx)

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._pressed is not None:
                action = self._pressed
                self._pressed = None
                self._redraw_action(action, False)
            return False
        _title, _accent, _border, buttons = self._spec()
        for action, rect, _label, _primary, _danger in buttons:
            if contains(rect, event.x, event.y):
                if self._pressed is not None:
                    self._redraw_action(self._pressed, False)
                self._pressed = action
                self._redraw_action(action, True)
                self._activate(action, ctx)
                return True
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False


class WifiKeyboardScreen(StockWifiKeyboardScreen):
    page = Page.WIFI_KB

    def __init__(
        self,
        panel: Panel,
        ui: NetworkUi,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, ui)
        self.panel = panel
        self.ui = ui
        self.display_page = display_page
        self._drawn = False
        self._input = ""
        self._symbols = False
        self._shift = False
        self._pressed: Optional[str] = None
        self._key_rects: Dict[str, Tuple[int, int, int, int]] = {}
        self._key_labels: Dict[str, str] = {}
        self._shown_input: Optional[str] = None

    def reset(self) -> None:
        super().reset()
        self._drawn = False
        self._input = ""
        self._symbols = False
        self._shift = False
        self._pressed = None
        self._key_rects = {}
        self._key_labels = {}
        self._shown_input = None

    def _rows(self) -> Tuple[Tuple[str, ...], ...]:
        return _SYMBOL_ROWS if self._symbols else _LETTER_ROWS

    def _label(self, action: str) -> str:
        if action == "shift":
            return "SHIFT"
        if action == "mode":
            return "123" if not self._symbols else "ABC"
        if action == "del":
            return "DEL"
        if len(action) == 1 and action.isalpha() and self._shift:
            return action.upper()
        return action

    def _build_keys(self) -> None:
        rows = self._rows()
        self._key_rects = {}
        self._key_labels = {}
        for row_index, row in enumerate(rows):
            y = _KEY_YS[row_index]
            for col_index, action in enumerate(row):
                x = _KEY_X0 + col_index * _KEY_STEP
                self._key_rects[action] = (x, y, _KEY_W, _KEY_H)
                self._key_labels[action] = self._label(action)

    def _draw_key(self, action: str, pressed: bool = False) -> None:
        rect = self._key_rects.get(action)
        if rect is None:
            return
        label = self._key_labels.get(action, action)
        active = (action == "shift" and self._shift) or (
            action == "mode" and self._symbols
        )
        font = 2 if len(label) == 1 else 1
        height = 16 if font == 2 else 11
        draw_button(
            self.panel,
            rect,
            label,
            BUTTON_ACTIVE if active else BUTTON_BG,
            ACCENT if active else BORDER,
            ACCENT if active else TEXT,
            font=font,
            height=height,
            pressed=pressed,
        )

    def _draw_keys(self) -> None:
        self._build_keys()
        for action in self._key_rects:
            self._draw_key(action, self._pressed == action)
        for action, rect, label in (
            ("cancel", _CANCEL_RECT, "CANCEL"),
            ("clear", _CLEAR_RECT, "CLEAR"),
            ("space", _SPACE_RECT, "SPACE"),
            ("connect", _CONNECT_RECT, "CONNECT"),
        ):
            draw_dialog_button(
                self.panel,
                rect,
                label,
                primary=action == "connect",
                pressed=self._pressed == action,
            )

    def _sync_input(self) -> None:
        if self._shown_input == self._input:
            return
        self._shown_input = self._input
        x, y, w, h = _INPUT_RECT
        fill(self.panel, x, y, w, h, PANEL)
        outline(self.panel, x, y, w, h, BORDER)
        if self._input:
            shown = "*" * min(len(self._input), 48)
            color = TEXT
        else:
            shown = "ENTER PASSWORD"
            color = MUTED
        text_font(
            self.panel, x + 8, y + 7, w - 16, 14, shown,
            color, PANEL, 2, 0,
        )

    def _draw(self) -> None:
        self.panel.send(visibility("t0", 0))
        draw_dialog_chrome(
            self.panel, "WI-FI PASSWORD", accent=ACCENT, border=ACCENT
        )
        selected = self.ui.selected
        ssid = (
            f"{selected.ssid}({selected.band})" if selected else "-"
        )
        text_font(self.panel, 16, 52, 448, 14, ssid, ACCENT, BG, 1, 0)
        self._shown_input = None
        self._sync_input()
        self._draw_keys()

    def update(self) -> None:
        if not self._drawn:
            self._drawn = True
            self._draw()
        else:
            self._sync_input()

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "cancel":
            ctx.show_page(Page.WIFI_LIST)
        elif action == "clear":
            self._input = ""
            self._sync_input()
        elif action == "space":
            self._input += " "
            self._sync_input()
        elif action == "del":
            self._input = self._input[:-1]
            self._sync_input()
        elif action == "shift":
            self._shift = not self._shift
            self._draw_keys()
        elif action == "mode":
            self._symbols = not self._symbols
            self._shift = False
            self._draw_keys()
        elif action == "connect":
            self.handle_text(self._input, ctx)
        elif len(action) == 1:
            char = action.upper() if self._shift and action.isalpha() else action
            self._input += char
            self._sync_input()

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == WifiKeyboardWidget.CANCEL:
            self._activate("cancel", ctx)
            return True
        return False

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid() or not event.pressed:
            return False
        action: Optional[str] = None
        for candidate, rect in self._key_rects.items():
            if contains(rect, event.x, event.y):
                action = candidate
                break
        if action is None:
            for candidate, rect in (
                ("cancel", _CANCEL_RECT),
                ("clear", _CLEAR_RECT),
                ("space", _SPACE_RECT),
                ("connect", _CONNECT_RECT),
            ):
                if contains(rect, event.x, event.y):
                    action = candidate
                    break
        if action is None:
            return False
        if action in self._key_rects:
            self._pressed = action
            self._draw_key(action, True)
            self._pressed = None
            self._activate(action, ctx)
            if action not in ("shift", "mode"):
                self._draw_key(action, False)
        else:
            self._activate(action, ctx)
        return True

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False


class WifiScanningScreen(StatusScreen):
    page = Page.WIFI_SCANNING
    title = "WI-FI"
    message = "Scanning networks..."
    accent = ACCENT
    border = ACCENT


class WifiConnectingScreen(StatusScreen):
    page = Page.WIFI_CONNECTING
    title = "WI-FI"
    message = "Connecting to Wi-Fi..."
    accent = ACCENT
    border = ACCENT

    def __init__(self, panel: Panel, display_page: int = 1) -> None:
        super().__init__(panel, display_page)
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        super().reset()
        self._pressed = None

    def _draw_back(self, pressed: bool = False) -> None:
        draw_button(
            self.panel,
            BUTTON_ONE,
            "BACK",
            BUTTON_BG,
            BORDER,
            TEXT,
            font=2,
            height=18,
            pressed=pressed,
        )

    def update(self) -> None:
        if self._drawn:
            return
        self._drawn = True
        self.panel.send(visibility("t0", 0))
        draw_status_page(
            self.panel,
            self.title,
            self.message,
            accent=self.accent,
            border=self.border,
        )
        self._draw_back()

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._pressed is not None:
                self._pressed = None
                self._draw_back()
            return False
        if contains(BUTTON_ONE, event.x, event.y):
            self._pressed = "back"
            self._draw_back(True)
            ctx.show_page(Page.WIFI_LIST)
            return True
        return False


class WifiSucceedScreen(DialogScreen, StockWifiSucceedScreen):
    page = Page.WIFI_SUCCEED
    title = "WI-FI CONNECTED"
    accent = ACCENT
    border = ACCENT
    buttons = (
        DialogButton("ok", BUTTON_ONE, "OK", primary=True),
    )

    def _dialog_message(self) -> str:
        return "Wi-Fi connection succeeded."

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        self.handle_component(WifiSucceedWidget.OK, ctx)


class WifiFailedScreen(DialogScreen, StockWifiFailedScreen):
    page = Page.WIFI_FAILED
    title = "WI-FI FAILED"
    accent = STOP_BORDER
    border = STOP_BORDER
    buttons = (
        DialogButton("ok", BUTTON_ONE, "OK", primary=True),
    )

    def _dialog_message(self) -> str:
        return "Could not connect to Wi-Fi."

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        self.handle_component(WifiFailedWidget.OK, ctx)
