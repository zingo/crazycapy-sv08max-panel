"""Stock Wi-Fi setup pages backed by NetworkManager."""

from __future__ import annotations

import time
from dataclasses import dataclass

from ..compat.sv08max.pages import (
    Page,
    WifiDialogWidget,
    WifiFailedWidget,
    WifiKeyboardWidget,
    WifiListWidget,
    WifiSucceedWidget,
)
from ..moonraker.state import PrinterState
from ..network import (
    WifiNetwork,
    forget_wifi_connection,
    saved_wifi_connections,
    set_wifi_enabled,
    wifi_connect,
    wifi_enabled,
    wifi_networks,
)
from ..panel.protocol import number, text
from ..panel.serial import Panel
from ..system_info import ethernet_link, interface_ipv4, wifi_signal, wifi_ssid
from .base import BaseScreen, ScreenContext
from .widgets import TftWriter

# 1.0.0 stock TFT uses wifi_0..wifi_3; 1.0.8 names are text22/text25/text23/text24.
_ROW_TEXT = (
    ("wifi_0", "text22"),
    ("wifi_1", "text25"),
    ("wifi_2", "text23"),
    ("wifi_3", "text24"),
)
_ROW_SIGNAL = ("t5", "t6", "t7", "t8")
_ROW_LOCK = ("q0", "q1", "q2", "q3")
_ROW_BARS = ("q4", "q5", "q6", "q7")
_HIGHLIGHT = 1983
_NORMAL = 65535


def _request_wifi_connect(
    ctx: ScreenContext, ssid: str, password: str
) -> bool:
    starter = getattr(ctx, "start_wifi_connect", None)
    if starter is None:
        return False
    starter(ssid, password)
    return True


@dataclass
class NetworkUi:
    selected: WifiNetwork | None = None
    forget_ssid: str = ""
    forget_uuid: str = ""
    forget_active: bool = False
    reload: bool = False
    dialog_mode: str = "info"


class WifiListScreen(BaseScreen):
    page = Page.WIFI_LIST

    def __init__(self, panel: Panel, state: PrinterState, ui: NetworkUi) -> None:
        self.panel = panel
        self.state = state
        self.ui = ui
        self.writer = TftWriter(panel)
        self.networks: list[WifiNetwork] = []
        self.page_index = 0
        self.enabled: bool | None = None
        self._loaded = False
        self._last_refresh = 0.0
        self._touch_start = 0.0
        self._suppress_next_click = False

    def reset(self) -> None:
        self.writer.reset()
        self._last_refresh = 0.0

    def update(self) -> None:
        now = time.monotonic()
        if now - self._last_refresh < 2.0 and self._last_refresh:
            return
        self._last_refresh = now
        self._refresh()
        self._draw()

    def _refresh(self) -> None:
        enabled = wifi_enabled()
        self.enabled = enabled if enabled is not None else True
        if not self.enabled:
            self.networks = []
            self._loaded = True
            return
        rescan = not self._loaded or self.ui.reload
        self.ui.reload = False
        self.networks = wifi_networks(rescan=rescan)
        self._loaded = True

    def _draw(self) -> None:
        enabled = self.enabled is not False
        eth_ip = interface_ipv4("eth0")
        eth_link = ethernet_link("eth0")
        eth_lines: list[str] = []
        if eth_ip:
            eth_lines.append(f"ETH IP: {eth_ip}")
            if eth_link:
                eth_lines.append(eth_link)
        elif eth_link:
            eth_lines.append("ETH up no IP")
        else:
            eth_lines.append("ETH down")
        wlan_ip = interface_ipv4("wlan0")
        ssid = wifi_ssid()
        if not enabled:
            wlan_lines = ["WLAN off"]
        elif wlan_ip:
            wlan_lines = [f"WLAN IP: {wlan_ip}", ssid]
        else:
            wlan_lines = ["WLAN IP: -", ssid]
        self.writer.font("t1", 2)
        self.writer.font("t2", 2)
        self.writer.lines("t1", eth_lines)
        self.writer.lines("t2", wlan_lines)
        switch_pic = 53 if enabled else 52
        self.writer.picture("b0", switch_pic)
        self.writer.picture2("b0", switch_pic)

        self.page_index = max(0, min(self.page_index, self._page_count() - 1))
        if enabled and self.page_index > 0:
            self.writer.picture("b3", 59)
            self.writer.picture2("b3", 60)
        else:
            self.writer.picture("b3", 29)
            self.writer.picture2("b3", 29)
        if enabled and self.page_index < self._page_count() - 1:
            self.writer.picture("b4", 59)
            self.writer.picture2("b4", 60)
        else:
            self.writer.picture("b4", 29)
            self.writer.picture2("b4", 29)

        for row in range(4):
            index = self.page_index * 4 + row
            network = (
                self.networks[index]
                if enabled and index < len(self.networks)
                else None
            )
            if network is None:
                for name in _ROW_TEXT[row]:
                    self.writer.text(name, "")
                    self.writer.color(name, _NORMAL)
                self.writer.text(_ROW_SIGNAL[row], "")
                self.writer.picture(_ROW_LOCK[row], 29)
                self.writer.picture(_ROW_BARS[row], 29)
                self.writer.color(_ROW_SIGNAL[row], _NORMAL)
                continue
            for name in _ROW_TEXT[row]:
                self.writer.text(
                    name, f"{network.ssid}({network.band})"
                )
            self.writer.text(_ROW_SIGNAL[row], f"{network.signal}%")
            lock_pic = 54 if network.secure else 55
            if network.active and row == 0:
                lock_pic = 73
            self.writer.picture(_ROW_LOCK[row], lock_pic)
            self.writer.picture(_ROW_BARS[row], _signal_pic(network.signal))
            color = _HIGHLIGHT if network.active else _NORMAL
            for name in _ROW_TEXT[row]:
                self.writer.color(name, color)
            self.writer.color(_ROW_SIGNAL[row], color)

    def _page_count(self) -> int:
        return max(1, (len(self.networks) + 3) // 4)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == WifiListWidget.SWITCH:
            self._toggle_wifi()
            return True
        if widget == WifiListWidget.PREV_PAGE:
            if self.page_index > 0:
                self.page_index -= 1
                self._draw()
            return True
        if widget == WifiListWidget.NEXT_PAGE:
            if self.page_index < self._page_count() - 1:
                self.page_index += 1
                self._draw()
            return True
        if widget == WifiListWidget.SCAN:
            self._scan(ctx)
            return True
        if WifiListWidget.NETWORK_0 <= widget <= WifiListWidget.NETWORK_3:
            if self._suppress_next_click:
                self._suppress_next_click = False
                return True
            self._select(widget - WifiListWidget.NETWORK_0, ctx)
            return True
        if widget == WifiListWidget.MENU_MAIN:
            ctx.show_page(Page.MAIN)
            return True
        if widget == WifiListWidget.MENU_TOOLS:
            ctx.show_page(Page.MOVE)
            return True
        if widget == WifiListWidget.MENU_FILES:
            ctx.show_page(Page.FILES)
            return True
        if widget in (WifiListWidget.MENU_SETTINGS, WifiListWidget.MENU_SYSTEM):
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == WifiListWidget.MENU_NETWORK:
            ctx.show_page(Page.WIFI_LIST)
            return True
        if widget == WifiListWidget.MENU_LEVEL:
            return True
        return False

    def handle_touch(self, event, ctx: ScreenContext) -> bool:
        if event.pressed:
            self._touch_start = time.monotonic()
            self._touch_y = event.y
            self._touch_x = event.x
            return True
        if self._touch_start and time.monotonic() - self._touch_start >= 0.8:
            self._suppress_next_click = True
            self._open_forget(self._touch_x, self._touch_y, ctx)
        self._touch_start = 0.0
        return True

    def _open_forget(self, x: int, y: int, ctx: ScreenContext) -> None:
        row = self._row_at(y)
        if row is None or not (60 <= x <= 300):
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

    def _row_at(self, y: int) -> int | None:
        bounds = ((125, 160), (160, 195), (195, 230), (230, 268))
        for row, (top, bottom) in enumerate(bounds):
            if top <= y < bottom:
                return row
        return None

    def _toggle_wifi(self) -> None:
        enabled = self.enabled if self.enabled is not None else True
        if set_wifi_enabled(not enabled):
            self._loaded = False
        self._last_refresh = 0.0
        self.update()

    def _scan(self, ctx: ScreenContext) -> None:
        self.page_index = 0
        ctx.show_page(Page.WIFI_SCANNING)
        self.enabled = wifi_enabled()
        self.networks = (
            wifi_networks(rescan=True) if self.enabled is not False else []
        )
        self._loaded = True
        self._last_refresh = 0.0
        ctx.show_page(Page.WIFI_LIST)

    def _select(self, row: int, ctx: ScreenContext) -> None:
        index = self.page_index * 4 + row
        if index >= len(self.networks):
            return
        network = self.networks[index]
        self.ui.selected = network
        if network.secure:
            ctx.show_page(Page.WIFI_KB)
            return
        self._connect(network.ssid, "", ctx)

    def _connect(self, ssid: str, password: str, ctx: ScreenContext) -> None:
        ctx.show_page(Page.WIFI_CONNECTING)
        if _request_wifi_connect(ctx, ssid, password):
            return
        ok, _ = wifi_connect(ssid, password)
        if ok:
            self._loaded = False
            ctx.show_page(Page.WIFI_SUCCEED)
        else:
            ctx.show_page(Page.WIFI_FAILED)


class WifiDialogScreen(BaseScreen):
    page = Page.WIFI_DIALOG

    def __init__(
        self, panel: Panel, state: PrinterState, ui: NetworkUi
    ) -> None:
        self.writer = TftWriter(panel)
        self.state = state
        self.ui = ui

    def reset(self) -> None:
        self.writer.reset()

    def update(self) -> None:
        self.writer.font("t0", 1)
        if self.ui.dialog_mode == "info":
            self.writer.text("b2", "Setup")
            self.writer.text("b1", "Back")
            self.writer.lines("t0", network_info_lines())
            return
        self.writer.text("b1", "Forget")
        self.writer.text("b2", "Cancel")
        lines = ["Forget saved Wi-Fi?", self.ui.forget_ssid]
        if self.ui.forget_active:
            lines.append("Current Wi-Fi: this will disconnect it.")
        lines.append("NetworkManager profile will be deleted.")
        self.writer.lines("t0", lines)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if self.ui.dialog_mode == "info":
            if widget == WifiDialogWidget.BUTTON_2:
                ctx.show_page(Page.WIFI_LIST)
                return True
            if widget == WifiDialogWidget.BUTTON_1:
                ctx.return_page()
                return True
            return False
        if widget == WifiDialogWidget.BUTTON_1:
            ok = forget_wifi_connection(self.ui.forget_uuid)
            if ok:
                self.ui.reload = True
                self.ui.forget_uuid = ""
            else:
                self.state.messages.info("Could not forget network", "Wi-Fi")
            ctx.show_page(Page.WIFI_LIST)
            return True
        if widget == WifiDialogWidget.BUTTON_2:
            ctx.show_page(Page.WIFI_LIST)
            return True
        return False


class WifiScanningScreen(BaseScreen):
    page = Page.WIFI_SCANNING

    def __init__(self, panel: Panel | None = None) -> None:
        pass


class WifiConnectingScreen(BaseScreen):
    page = Page.WIFI_CONNECTING

    def __init__(self, panel: Panel | None = None) -> None:
        pass


class WifiKeyboardScreen(BaseScreen):
    page = Page.WIFI_KB

    def __init__(self, panel: Panel, ui: NetworkUi) -> None:
        self.panel = panel
        self.ui = ui
        self.writer = TftWriter(panel)
        self._initialized = False

    def reset(self) -> None:
        self.writer.reset()
        self._initialized = False

    def update(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        selected = self.ui.selected
        if selected is None:
            return
        self.writer.text("t0", f"{selected.ssid}({selected.band})")
        self.writer.text("text2", "")
        self.panel.send(text("input", ""))
        self.panel.send(number("va0", 0))

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == WifiKeyboardWidget.CANCEL:
            ctx.show_page(Page.WIFI_LIST)
            return True
        return False

    def handle_text(self, value: str, ctx: ScreenContext) -> bool:
        selected = self.ui.selected
        if selected is None:
            ctx.show_page(Page.WIFI_LIST)
            return True
        ctx.show_page(Page.WIFI_CONNECTING)
        if _request_wifi_connect(ctx, selected.ssid, value):
            return True
        ok, _ = wifi_connect(selected.ssid, value)
        if ok:
            self.ui.selected = None
            ctx.show_page(Page.WIFI_SUCCEED)
        else:
            ctx.show_page(Page.WIFI_FAILED)
        return True


class WifiSucceedScreen(BaseScreen):
    page = Page.WIFI_SUCCEED

    def __init__(
        self,
        panel: Panel | None = None,
        ui: NetworkUi | None = None,
        display_page: int | None = None,
    ) -> None:
        self.ui = ui

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == WifiSucceedWidget.OK:
            if self.ui is not None:
                self.ui.selected = None
            ctx.show_page(Page.WIFI_LIST)
            return True
        return False


class WifiFailedScreen(BaseScreen):
    page = Page.WIFI_FAILED

    def __init__(
        self,
        panel: Panel | None = None,
        display_page: int | None = None,
    ) -> None:
        pass

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == WifiFailedWidget.OK:
            ctx.show_page(Page.WIFI_LIST)
            return True
        return False


def network_info_lines() -> list[str]:
    eth_ip = interface_ipv4("eth0")
    eth_link = ethernet_link("eth0")
    lines: list[str] = []
    if eth_ip:
        lines.append(f"ETH IP: {eth_ip}")
        if eth_link:
            lines.append(eth_link)
    else:
        lines.append("ETH down")
    wlan_ip = interface_ipv4("wlan0")
    ssid = wifi_ssid()
    if wlan_ip:
        signal = wifi_signal()
        suffix = f" ({signal})" if signal else ""
        lines.append(f"WLAN IP: {wlan_ip}{suffix}")
    else:
        lines.append("WLAN IP: -")
    lines.append(f"SSID: {ssid}")
    return lines


def _signal_pic(signal: int) -> int:
    if signal >= 75:
        return 58
    if signal >= 50:
        return 57
    if signal >= 25:
        return 56
    return 55
