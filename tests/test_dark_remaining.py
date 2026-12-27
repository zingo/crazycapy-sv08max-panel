import unittest
from unittest.mock import patch

from crazycapy_sv08max_panel.compat.sv08max.pages import (
    FilamentToolsWidget,
    Page,
    WifiWidget,
)
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.panel.protocol import TouchEvent
from crazycapy_sv08max_panel.themes.dark.filament import (
    FilamentScreen as DarkFilamentScreen,
)
from crazycapy_sv08max_panel.themes.dark.filament import (
    FilamentToolsScreen as DarkFilamentToolsScreen,
)
from crazycapy_sv08max_panel.themes.dark.pause_tip import (
    PauseTipScreen as DarkPauseTipScreen,
)
from crazycapy_sv08max_panel.themes.dark.theme_select import (
    ThemeSelectScreen as DarkThemeSelectScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi import (
    WifiScreen as DarkWifiScreen,
)


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True

    def text(self) -> bytes:
        return b"".join(self.sent)


class FakeContext:
    def __init__(self) -> None:
        self.pages: list[Page] = []
        self.gcode: list[str] = []
        self.themes: list[str] = []
        self.return_target = Page.MAIN

    def show_page(self, page: Page) -> None:
        self.pages.append(page)

    def return_page(self) -> None:
        self.pages.append(self.return_target)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)

    def set_theme(self, theme: str) -> None:
        self.themes.append(theme)


def _tap(screen: object, x: int, y: int, ctx: FakeContext) -> bool:
    handle_touch = getattr(screen, "handle_touch")
    pressed = handle_touch(TouchEvent(x, y, True), ctx)
    handle_touch(TouchEvent(x, y, False), ctx)
    return bool(pressed)


class DarkFilamentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.panel = FakePanel()
        self.state = PrinterState()
        self.state.has_long_unload = True

    def test_filament_page_draws_and_runs_actions(self) -> None:
        screen = DarkFilamentScreen(self.panel, self.state)
        screen.reset()
        screen.update()
        sent = self.panel.text()
        for value in (
            b'"FILAMENT"', b'"LOAD"', b'"UNLOAD"',
            b'"LONG UNLOAD"', b'"BACK"', b"vis t0,0",
        ):
            self.assertIn(value, sent)
        self.assertEqual(screen.display_page, 1)
        panel_sent = len(self.panel.sent)
        screen.update()
        self.assertEqual(len(self.panel.sent), panel_sent)

        ctx = FakeContext()
        self.assertTrue(_tap(screen, 90, 130, ctx))
        self.assertTrue(_tap(screen, 240, 130, ctx))
        self.assertTrue(_tap(screen, 388, 130, ctx))
        self.assertEqual(
            ctx.gcode,
            ["LOAD_FILAMENT", "UNLOAD_FILAMENT", "BUFFER_LONG_UNLOAD_FILAMENT"],
        )
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 43, 24, ctx))
        self.assertEqual(ctx.pages, [Page.MAIN])

        ctx = FakeContext()
        self.assertTrue(screen.handle_component(5, ctx))
        self.assertEqual(ctx.gcode, ["LOAD_FILAMENT"])

    def test_filament_long_unload_warns_without_buffer(self) -> None:
        self.state.has_long_unload = False
        screen = DarkFilamentScreen(self.panel, self.state)
        screen.reset()
        screen.update()
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 388, 130, ctx))
        self.assertEqual(ctx.gcode, [])
        self.assertIn("Buffer disabled", self.state.messages.current.text)

    def test_filament_tools_page_sidebar_and_actions(self) -> None:
        screen = DarkFilamentToolsScreen(self.panel, self.state)
        screen.reset()
        screen.update()
        sent = self.panel.text()
        for value in (
            b'"FILAMENT"', b'"EXTRUDER / LOAD & UNLOAD"',
            b'"LOAD"', b'"UNLOAD"', b'"LONG UNLOAD"',
            b'"BUFFER READY"', b'"Home"', b'"Move"', b'"Files"',
            b'"Setup"', b'"BACK"', b"vis t0,0",
        ):
            self.assertIn(value, sent)
        self.assertEqual(screen.display_page, 1)

        ctx = FakeContext()
        self.assertTrue(_tap(screen, 160, 130, ctx))
        self.assertTrue(_tap(screen, 374, 130, ctx))
        self.assertTrue(_tap(screen, 260, 198, ctx))
        self.assertEqual(
            ctx.gcode,
            ["LOAD_FILAMENT", "UNLOAD_FILAMENT", "BUFFER_LONG_UNLOAD_FILAMENT"],
        )
        for point, expected in (
            ((30, 37), Page.MAIN),
            ((30, 101), Page.MOVE),
            ((30, 165), Page.FILES),
            ((30, 229), Page.SYSTEM),
            ((97, 21), Page.MOVE),
        ):
            sidebar_ctx = FakeContext()
            self.assertTrue(_tap(screen, *point, sidebar_ctx))
            self.assertEqual(sidebar_ctx.pages, [expected])

        ctx = FakeContext()
        self.assertTrue(
            screen.handle_component(FilamentToolsWidget.MENU_SETTINGS, ctx)
        )
        self.assertEqual(ctx.pages, [Page.SYSTEM])


class DarkPauseTipTests(unittest.TestCase):
    def test_pause_tip_draws_and_returns(self) -> None:
        panel = FakePanel()
        screen = DarkPauseTipScreen(panel)
        screen.reset()
        screen.update()
        sent = panel.text()
        for value in (
            b'"PAUSE PRINT"',
            b"Pause the print before loading or unloading filament.",
            b'"OK"',
            b"vis t0,0",
        ):
            self.assertIn(value, sent)
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 240, 236, ctx))
        self.assertEqual(ctx.pages, [Page.MAIN])
        ctx = FakeContext()
        self.assertTrue(screen.handle_component(0, ctx))
        self.assertEqual(ctx.pages, [Page.MAIN])


class DarkWifiLegacyTests(unittest.TestCase):
    @patch(
        "crazycapy_sv08max_panel.screens.wifi_setup.wifi_signal",
        return_value="-49 dBm",
    )
    @patch(
        "crazycapy_sv08max_panel.screens.wifi_setup.wifi_ssid",
        return_value="Home",
    )
    @patch(
        "crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link",
        return_value="1000 Mbps full duplex",
    )
    @patch(
        "crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4",
        return_value="192.0.2.5",
    )
    def test_wifi_popup_draws_info_and_confirms(
        self, ipv4, link, ssid, signal
    ) -> None:
        panel = FakePanel()
        screen = DarkWifiScreen(panel)
        screen.reset()
        screen.update()
        sent = panel.text()
        for value in (
            b'"WI-FI"', b"ETH IP: 192.0.2.5",
            b"WLAN IP: 192.0.2.5 (-49 dBm)",
            b"SSID: Home", b'"OK"', b"vis t0,0",
        ):
            self.assertIn(value, sent)
        self.assertEqual(screen.display_page, 1)
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 240, 236, ctx))
        self.assertEqual(ctx.pages, [Page.MAIN])
        ctx = FakeContext()
        self.assertTrue(screen.handle_component(WifiWidget.OK, ctx))
        self.assertEqual(ctx.pages, [Page.MAIN])


class DarkThemeSelectTests(unittest.TestCase):
    def setUp(self) -> None:
        self.panel = FakePanel()
        self.state = PrinterState()
        self.state.ui_theme = "dark"

    def test_theme_page_lists_selects_and_goes_back(self) -> None:
        from crazycapy_sv08max_panel.themes.dark.theme_select import (
            DARK_PALETTE,
        )

        screen = DarkThemeSelectScreen(self.panel, self.state)
        screen.reset()
        screen.update()
        sent = self.panel.text()
        self.assertIn(
            f"fill 0,0,480,272,{DARK_PALETTE.bg}".encode(), sent
        )
        for value in (
            b'"THEME"', b'"stock"', b'"dark  (current)"',
            b'"BACK"', b'"CURRENT: DARK"', b"vis t0,0",
        ):
            self.assertIn(value, sent)
        self.assertEqual(screen.display_page, 1)

        ctx = FakeContext()
        self.assertTrue(_tap(screen, 100, 80, ctx))
        self.assertEqual(ctx.themes, ["stock"])
        ctx = FakeContext()
        ctx.return_target = Page.SYSTEM
        self.assertTrue(_tap(screen, 40, 24, ctx))
        self.assertEqual(ctx.pages, [Page.SYSTEM])

    def test_theme_page_paginates_extra_themes(self) -> None:
        with patch(
            "crazycapy_sv08max_panel.screens.theme_select.available_themes",
            return_value=["stock", "dark", "light", "solar", "mono"],
        ):
            screen = DarkThemeSelectScreen(self.panel, self.state)
            screen.reset()
            screen.update()
            self.assertIn(b'"1/2"', self.panel.text())
            panel_sent = len(self.panel.sent)
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 427, 234, ctx))
            self.assertGreater(len(self.panel.sent), panel_sent)
            self.assertEqual(screen._page, 1)
            self.assertIn(b'"2/2"', self.panel.text())
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 53, 234, ctx))
            self.assertEqual(screen._page, 0)
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 100, 60, ctx))
            self.assertEqual(ctx.themes, ["stock"])


if __name__ == "__main__":
    unittest.main()
