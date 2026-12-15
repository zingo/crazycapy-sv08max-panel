"""Compatibility-mode Wi-Fi/IP popup."""

from __future__ import annotations

import time

from ..compat.sv08max.objects import WIFI_ETH, WIFI_WLAN
from ..compat.sv08max.pages import Page, WifiWidget
from ..panel.serial import Panel
from ..system_info import ethernet_link, interface_ipv4, wifi_signal, wifi_ssid
from .base import BaseScreen, ScreenContext
from .widgets import TftWriter


class WifiScreen(BaseScreen):
    page = Page.WIFI

    def __init__(self, panel: Panel) -> None:
        self.writer = TftWriter(panel)
        self._last_update = 0.0

    def reset(self) -> None:
        self.writer.reset()
        self._last_update = 0.0

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == WifiWidget.OK:
            ctx.return_page()
            return True
        return False

    def update(self) -> None:
        now = time.monotonic()
        if now - self._last_update < 1.0:
            return
        self._last_update = now
        eth_ip = interface_ipv4("eth0")
        wlan_ip = interface_ipv4("wlan0")
        ssid = wifi_ssid()
        link = ethernet_link("eth0")
        eth_lines = []
        if eth_ip:
            eth_lines.append(f"ETH IP: {eth_ip}")
            if link:
                eth_lines.append(link)
        if wlan_ip:
            signal = wifi_signal()
            suffix = f" ({signal})" if signal else ""
            wlan_lines = [f"WLAN IP: {wlan_ip}{suffix}"]
        else:
            wlan_lines = ["WLAN IP: -"]
        wlan_lines.append(f"SSID: {ssid}")

        width = max(len(line) for line in eth_lines + wlan_lines)
        if eth_lines:
            self.writer.lines(WIFI_ETH, [line.ljust(width) for line in eth_lines])
        else:
            self.writer.text(WIFI_ETH, "")
        self.writer.lines(WIFI_WLAN, [line.ljust(width) for line in wlan_lines])
