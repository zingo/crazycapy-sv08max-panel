"""Dark canvas legacy Wi-Fi/IP popup."""

from __future__ import annotations

from ...compat.sv08max.pages import Page, WifiWidget
from ...panel.serial import Panel
from ...screens import wifi_setup as stock_wifi
from ...screens.base import ScreenContext
from ...screens.wifi import WifiScreen as StockWifiScreen
from .common.dialogs import (
    BUTTON_ONE,
    DialogButton,
    DialogScreen,
)
from .common.style import ACCENT


class WifiScreen(DialogScreen, StockWifiScreen):
    page = Page.WIFI
    title = "WI-FI"
    accent = ACCENT
    border = ACCENT
    buttons = (
        DialogButton("ok", BUTTON_ONE, "OK", primary=True),
    )

    def __init__(
        self, panel: Panel, display_page: int = 1
    ) -> None:
        self._message = ""
        super().__init__(panel, display_page=display_page)

    def _dialog_key(self) -> object:
        self._message = "\n".join(stock_wifi.network_info_lines())
        return self._message

    def _dialog_message(self) -> str:
        return self._message

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        self.handle_component(WifiWidget.OK, ctx)
