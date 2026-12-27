import unittest
from unittest.mock import patch

from crazycapy_sv08max_panel.compat.sv08max.pages import (
    AboutWidget,
    CalibrationWidget,
    LanguageWidget,
    Page,
    SystemWidget,
    WifiDialogWidget,
    WifiListWidget,
    WifiSucceedWidget,
)
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.network import SavedWifi, WifiNetwork
from crazycapy_sv08max_panel.panel.protocol import TouchEvent
from crazycapy_sv08max_panel.screens.wifi_setup import NetworkUi
from crazycapy_sv08max_panel.themes import load_screen_class
from crazycapy_sv08max_panel.themes.dark.about import (
    AboutScreen as DarkAboutScreen,
)
from crazycapy_sv08max_panel.themes.dark.calibration import (
    CalibrationScreen as DarkCalibrationScreen,
)
from crazycapy_sv08max_panel.themes.dark.calibration_status import (
    AutoLevelingScreen as DarkAutoLevelingScreen,
)
from crazycapy_sv08max_panel.themes.dark.calibration_status import (
    PidCalibratingScreen as DarkPidCalibratingScreen,
)
from crazycapy_sv08max_panel.themes.dark.calibration_status import (
    SavingScreen as DarkSavingScreen,
)
from crazycapy_sv08max_panel.themes.dark.calibration_status import (
    VibrationCalibratingScreen as DarkVibrationCalibratingScreen,
)
from crazycapy_sv08max_panel.themes.dark.language import (
    LanguageScreen as DarkLanguageScreen,
)
from crazycapy_sv08max_panel.themes.dark.settings import (
    SettingsScreen as DarkSettingsScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi_setup import (
    WifiConnectingScreen as DarkWifiConnectingScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi_setup import (
    WifiDialogScreen as DarkWifiDialogScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi_setup import (
    WifiFailedScreen as DarkWifiFailedScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi_setup import (
    WifiKeyboardScreen as DarkWifiKeyboardScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi_setup import (
    WifiListScreen as DarkWifiListScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi_setup import (
    WifiScanningScreen as DarkWifiScanningScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi_setup import (
    WifiSucceedScreen as DarkWifiSucceedScreen,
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
        self.languages: list[str] = []
        self.calibrations: list[str] = []
        self.switched_to_stock = False
        self.state: PrinterState | None = None

    def show_page(self, page: Page) -> None:
        self.pages.append(page)

    def return_page(self) -> None:
        self.pages.append(Page.MAIN)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)

    def start_calibration(self, action: str) -> None:
        self.calibrations.append(action)

    def switch_to_stock(self) -> None:
        self.switched_to_stock = True

    def set_language(self, language: str) -> None:
        self.languages.append(language)
        if self.state is not None:
            self.state.language = language


class AsyncConnectContext(FakeContext):
    def __init__(self) -> None:
        super().__init__()
        self.connections: list[tuple[str, str]] = []

    def start_wifi_connect(self, ssid: str, password: str) -> None:
        self.connections.append((ssid, password))


def _tap(screen: object, x: int, y: int, ctx: FakeContext) -> bool:
    handle_touch = getattr(screen, "handle_touch")
    pressed = handle_touch(TouchEvent(x, y, True), ctx)
    handle_touch(TouchEvent(x, y, False), ctx)
    return bool(pressed)


class DarkSettingsThemeTests(unittest.TestCase):
    def test_all_settings_pages_load_from_dark_theme(self) -> None:
        fallbacks: dict[str, str] = {}
        for module, name, cls in (
            ("settings", "SettingsScreen", DarkSettingsScreen),
            ("language", "LanguageScreen", DarkLanguageScreen),
            ("about", "AboutScreen", DarkAboutScreen),
            ("calibration", "CalibrationScreen", DarkCalibrationScreen),
            (
                "calibration_status",
                "AutoLevelingScreen",
                DarkAutoLevelingScreen,
            ),
            (
                "calibration_status",
                "VibrationCalibratingScreen",
                DarkVibrationCalibratingScreen,
            ),
            (
                "calibration_status",
                "PidCalibratingScreen",
                DarkPidCalibratingScreen,
            ),
            ("calibration_status", "SavingScreen", DarkSavingScreen),
            ("wifi_setup", "WifiListScreen", DarkWifiListScreen),
            ("wifi_setup", "WifiDialogScreen", DarkWifiDialogScreen),
            ("wifi_setup", "WifiScanningScreen", DarkWifiScanningScreen),
            ("wifi_setup", "WifiConnectingScreen", DarkWifiConnectingScreen),
            ("wifi_setup", "WifiSucceedScreen", DarkWifiSucceedScreen),
            ("wifi_setup", "WifiFailedScreen", DarkWifiFailedScreen),
            ("wifi_setup", "WifiKeyboardScreen", DarkWifiKeyboardScreen),
        ):
            self.assertIs(
                load_screen_class(module, name, "dark", fallbacks), cls
            )
        self.assertEqual(fallbacks, {})


class DarkSettingsScreenTests(unittest.TestCase):
    def test_settings_screen_draws_and_routes_actions(self) -> None:
        panel = FakePanel()
        state = PrinterState()
        state.ui_theme = "dark"
        with patch(
            "crazycapy_sv08max_panel.themes.dark.settings.wifi_enabled",
            return_value=True,
        ):
            screen = DarkSettingsScreen(panel, state)
            screen.reset()
            screen.update()
        sent = panel.text()
        for value in (
            b'"Home"', b'"Move"', b'"Files"', b'"Setup"',
            b'"SETTINGS"', b'"Language"', b'"Theme"',
            b'"Current: dark"', b'"Chamber"', b'"3D box / sensor display"',
            b'"Network"', b'"Wi-Fi: ON"', b'"Calibration"',
            b'"About"', b'"Jump to Stock"',
        ):
            self.assertIn(value, sent)
        self.assertEqual(screen.display_page, 1)
        panel.sent.clear()
        with patch(
            "crazycapy_sv08max_panel.themes.dark.settings.wifi_enabled",
            return_value=True,
        ):
            screen.update()
        self.assertEqual(panel.sent, [])

        ctx = FakeContext()
        for point, expected in (
            ((164, 67), Page.LANGUAGE),
            ((372, 67), Page.WIFI_LIST),
            ((164, 113), Page.THEME_SELECT),
            ((372, 113), Page.TEMP_SETUP),
            ((164, 159), Page.CALIBRATION),
            ((372, 159), Page.ABOUT),
            ((30, 165), Page.FILES),
        ):
            point_ctx = FakeContext()
            self.assertTrue(_tap(screen, *point, point_ctx))
            self.assertEqual(point_ctx.pages, [expected])
        self.assertTrue(_tap(screen, 300, 203, ctx))
        self.assertTrue(ctx.switched_to_stock)
        ctx = FakeContext()
        screen.handle_component(SystemWidget.CALIBRATION, ctx)
        screen.handle_component(SystemWidget.MENU_FILES, ctx)
        self.assertEqual(ctx.pages, [Page.CALIBRATION, Page.FILES])

    def test_settings_network_tile_shows_wifi_off(self) -> None:
        panel = FakePanel()
        state = PrinterState()
        with patch(
            "crazycapy_sv08max_panel.themes.dark.settings.wifi_enabled",
            return_value=False,
        ):
            screen = DarkSettingsScreen(panel, state)
            screen.reset()
            screen.update()
        self.assertIn(b'"Wi-Fi: OFF"', panel.text())

    def test_dark_language_screen_selects_and_navigates(self) -> None:
        panel = FakePanel()
        state = PrinterState()
        screen = DarkLanguageScreen(panel, state)
        screen.reset()
        screen.update()
        sent = panel.text()
        for value in (
            b'"LANGUAGE"',
            b'"English"',
            b'"Chinese"',
            b'"French"',
            b"NOTE: LANGUAGE APPLIES TO STOCK THEME ONLY",
            b'"CURRENT: EN"',
        ):
            self.assertIn(value, sent)
        ctx = FakeContext()
        ctx.state = state
        self.assertTrue(_tap(screen, 372, 108, ctx))
        self.assertEqual(ctx.languages, ["de"])
        self.assertEqual(state.language, "de")
        self.assertIn(b'"CURRENT: DE"', panel.text())
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 97, 21, ctx))
        self.assertEqual(ctx.pages, [Page.SYSTEM])
        ctx = FakeContext()
        self.assertTrue(screen.handle_component(LanguageWidget.MENU_FILES, ctx))
        self.assertEqual(ctx.pages, [Page.FILES])

    def test_dark_about_screen_versions_and_actions(self) -> None:
        panel = FakePanel()
        state = PrinterState()
        state.klipper_version = "v0.14.0-8-gf7e0207c"
        state.latest_klipper_version = "v0.14.1"
        state.demon_version = "v3.2.2-25-g8b686181"
        screen = DarkAboutScreen(panel, state)
        screen.reset()
        screen.update()
        sent = panel.text()
        ordered = (
            b'"ABOUT"', b'"Current Klipper"', b'"0.14.0-8"',
            b'"Latest Klipper"', b'"0.14.1"', b'"Panel"',
            b'"Demon Tools"', b'"3.2.2-25"',
            b'"Icons: Bootstrap Icons (MIT)"',
            b'"UPDATE VIA MAINSAIL / FLUIDD"',
            b'"Open the WebUI to update Klipper and this panel."',
        )
        last = -1
        for value in ordered:
            index = sent.find(value)
            self.assertGreaterEqual(index, 0, value)
            self.assertGreater(index, last, value)
            last = index
        self.assertNotIn(b'"UPDATE TBD"', sent)
        ctx = FakeContext()
        self.assertFalse(_tap(screen, 394, 208, ctx))
        self.assertIsNone(state.messages.current)
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 97, 21, ctx))
        self.assertEqual(ctx.pages, [Page.SYSTEM])
        ctx = FakeContext()
        self.assertTrue(screen.handle_component(AboutWidget.UPDATE, ctx))
        self.assertTrue(screen.handle_component(AboutWidget.OK, ctx))
        self.assertEqual(ctx.pages, [Page.SYSTEM])
        self.assertIsNone(state.messages.current)

    def test_dark_calibration_screen_actions_and_completion(self) -> None:
        panel = FakePanel()
        state = PrinterState()
        screen = DarkCalibrationScreen(panel, state)
        screen.reset()
        screen.update()
        sent = panel.text()
        for value in (
            b'"CALIBRATION"', b'"Gantry Level"', b'"Vibration"',
            b'"Temp PID"', b'"Eddy Calibration"', b'"MAINSAIL/FLUIDD"',
            b'"SAVE"',
        ):
            self.assertIn(value, sent)
        self.assertNotIn(b'"TBD"', sent)
        ctx = FakeContext()
        for point in ((150, 61), (150, 95), (150, 129)):
            self.assertTrue(_tap(screen, *point, ctx))
        self.assertEqual(ctx.calibrations, ["gantry", "vibration", "pid"])
        ctx = FakeContext()
        screen.handle_component(CalibrationWidget.BACK, ctx)
        self.assertEqual(ctx.pages, [Page.SYSTEM])
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 150, 61, ctx))
        screen.mark_success("gantry")
        panel.sent.clear()
        screen.update()
        self.assertIn(b'"DONE"', panel.text())
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 394, 212, ctx))
        self.assertEqual(ctx.calibrations, ["save"])
        ctx = FakeContext()
        self.assertTrue(_tap(screen, 150, 163, ctx))
        self.assertIn("Klipper Eddy setup guide", state.messages.current.text)


    def test_dark_calibration_status_and_saving_pages(self) -> None:
        cases = (
            (DarkAutoLevelingScreen, b"Auto-leveling in progress..."),
            (
                DarkVibrationCalibratingScreen,
                b"Vibration calibration in progress...",
            ),
            (DarkPidCalibratingScreen, b"PID calibration in progress..."),
            (DarkSavingScreen, b"Saving configuration..."),
        )
        for cls, message in cases:
            panel = FakePanel()
            screen = cls(panel)
            screen.reset()
            screen.update()
            self.assertEqual(screen.display_page, 1)
            sent = panel.text()
            self.assertIn(message, sent)
            self.assertIn(b"vis t0,0", sent)
            panel.sent.clear()
            screen.update()
            self.assertEqual(panel.sent, [])


class DarkWifiScreenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.panel = FakePanel()
        self.state = PrinterState()
        self.ui = NetworkUi()

    def _patch_network(self):
        return (
            patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.wifi_enabled",
                return_value=True,
            ),
            patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.wifi_networks",
                return_value=[
                    WifiNetwork("Home", 82, 5180, True, True),
                    WifiNetwork("Cafe", 44, 2462, False, False),
                ],
            ),
            patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4",
                return_value="192.0.2.5",
            ),
            patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link",
                return_value="1000 Mbps full duplex",
            ),
            patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.wifi_ssid",
                return_value="Home",
            ),
            patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.wifi_signal",
                return_value="-49 dBm",
            ),
        )

    def test_wifi_list_draws_navigates_and_toggles(self) -> None:
        patches = self._patch_network()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
            screen = DarkWifiListScreen(self.panel, self.state, self.ui)
            screen.reset()
            screen.update()
            sent = self.panel.text()
            for value in (
                b'"NETWORK"', b'"WIFI ON"', b'"Home(5G)"',
                b'"Cafe(2.4G)"', b'"82%  LOCK"', b'"44%  OPEN"',
                b'"SCAN"', b'"1/1"', b'"BACK"',
            ):
                self.assertIn(value, sent)
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 200, 140, ctx))
            self.assertEqual(ctx.pages, [Page.WIFI_KB])
            self.assertEqual(self.ui.selected.ssid, "Home")
            with patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.wifi_connect",
                return_value=(True, ""),
            ) as connect:
                self.assertTrue(_tap(screen, 200, 174, ctx))
                connect.assert_called_once_with("Cafe", "")
            self.assertEqual(
                ctx.pages, [Page.WIFI_KB, Page.WIFI_CONNECTING, Page.WIFI_SUCCEED]
            )
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 30, 165, ctx))
            self.assertEqual(ctx.pages, [Page.FILES])
            with patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.set_wifi_enabled",
                return_value=True,
            ):
                self.assertTrue(_tap(screen, 421, 20, ctx))
            with patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.wifi_networks",
                return_value=[],
            ) as networks, patch(
                "crazycapy_sv08max_panel.screens.wifi_setup.wifi_enabled",
                return_value=True,
            ):
                self.assertTrue(_tap(screen, 424, 106, ctx))
                networks.assert_called_with(rescan=True)
            self.assertEqual(ctx.pages[-2:], [Page.WIFI_SCANNING, Page.WIFI_LIST])

    def test_wifi_list_back_button_and_no_periodic_redraw(self) -> None:
        patches = self._patch_network()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
            screen = DarkWifiListScreen(self.panel, self.state, self.ui)
            screen.reset()
            screen.update()
            sent_after_draw = len(self.panel.sent)
            screen._last_refresh = 0.0
            screen.update()
            self.assertEqual(len(self.panel.sent), sent_after_draw)
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 95, 20, ctx))
            self.assertEqual(ctx.pages, [Page.SYSTEM])

    def test_wifi_list_long_press_opens_forget_dialog(self) -> None:
        patches = self._patch_network()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patch(
            "crazycapy_sv08max_panel.themes.dark.wifi_setup.saved_wifi_connections",
            return_value=[SavedWifi("uuid-1", "Home", True)],
        ):
            screen = DarkWifiListScreen(self.panel, self.state, self.ui)
            screen.reset()
            screen.update()
            ctx = FakeContext()
            with patch(
                "crazycapy_sv08max_panel.themes.dark.wifi_setup.time.monotonic",
                side_effect=[10.0, 11.0],
            ):
                self.assertTrue(
                    screen.handle_touch(TouchEvent(200, 140, True), ctx)
                )
                self.assertTrue(
                    screen.handle_touch(TouchEvent(200, 140, False), ctx)
                )
            self.assertEqual(ctx.pages, [Page.WIFI_DIALOG])
            self.assertEqual(self.ui.forget_uuid, "uuid-1")
            self.assertEqual(self.ui.forget_ssid, "Home")
            self.assertEqual(self.ui.dialog_mode, "forget")

    def test_wifi_list_clamps_stale_page_index(self) -> None:
        patches = self._patch_network()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
            screen = DarkWifiListScreen(self.panel, self.state, self.ui)
            screen.page_index = 5
            screen.reset()
            screen.update()
            sent = self.panel.text()
            self.assertIn(b'"1/1"', sent)
            self.assertIn(b'"Home(5G)"', sent)
            self.assertEqual(screen.page_index, 0)

    def test_wifi_list_disabled_and_component_navigation(self) -> None:
        with patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.wifi_enabled",
            return_value=False,
        ), patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4",
            return_value="",
        ), patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link",
            return_value="",
        ), patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.wifi_ssid",
            return_value="",
        ):
            screen = DarkWifiListScreen(self.panel, self.state, self.ui)
            screen.reset()
            screen.update()
            self.assertIn(b"Wi-Fi is off", self.panel.text())
        ctx = FakeContext()
        screen.handle_component(WifiListWidget.MENU_FILES, ctx)
        self.assertEqual(ctx.pages, [Page.FILES])

    def test_wifi_dialog_info_and_forget_modes(self) -> None:
        with patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4",
            return_value="192.0.2.5",
        ), patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link",
            return_value="1000 Mbps full duplex",
        ), patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.wifi_ssid",
            return_value="Home",
        ), patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.wifi_signal",
            return_value="-49 dBm",
        ):
            self.ui.dialog_mode = "info"
            screen = DarkWifiDialogScreen(self.panel, self.state, self.ui)
            screen.reset()
            screen.update()
            sent = self.panel.text()
            for value in (
                b'"NETWORK"', b'"BACK"', b'"SETUP"',
                b"ETH IP: 192.0.2.5", b"SSID: Home",
            ):
                self.assertIn(value, sent)
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 352, 236, ctx))
            self.assertEqual(ctx.pages, [Page.WIFI_LIST])
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 128, 236, ctx))
            self.assertEqual(ctx.pages, [Page.MAIN])

        self.ui.dialog_mode = "forget"
        self.ui.forget_ssid = "Home"
        self.ui.forget_uuid = "uuid-1"
        self.ui.forget_active = True
        with patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.forget_wifi_connection",
            return_value=True,
        ) as forget:
            screen = DarkWifiDialogScreen(self.panel, self.state, self.ui)
            screen.reset()
            self.panel.sent.clear()
            screen.update()
            sent = self.panel.text()
            for value in (
                b'"FORGET WI-FI?"', b'"CANCEL"', b'"FORGET"',
                b"Forget saved Wi-Fi?", b"disconnect it",
            ):
                self.assertIn(value, sent)
            ctx = FakeContext()
            self.assertTrue(_tap(screen, 352, 236, ctx))
            forget.assert_called_once_with("uuid-1")
            self.assertTrue(self.ui.reload)
            self.assertEqual(ctx.pages, [Page.WIFI_LIST])
            self.assertTrue(screen.handle_component(WifiDialogWidget.BUTTON_2, ctx))

    def _keyboard_tap(
        self, screen: DarkWifiKeyboardScreen, action: str, ctx: FakeContext
    ) -> None:
        rect = screen._key_rects.get(action)
        if rect is not None:
            x = rect[0] + rect[2] // 2
            y = rect[1] + rect[3] // 2
        else:
            x, y = {
                "cancel": (61, 240),
                "clear": (157, 240),
                "space": (253, 240),
                "connect": (385, 240),
            }[action]
        self.assertTrue(_tap(screen, x, y, ctx))

    def test_wifi_connect_requests_async_context_without_blocking(self) -> None:
        patches = self._patch_network()
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.wifi_connect",
            side_effect=AssertionError("blocking connect"),
        ):
            screen = DarkWifiListScreen(self.panel, self.state, self.ui)
            screen.reset()
            screen.update()
            ctx = AsyncConnectContext()
            self.assertTrue(_tap(screen, 200, 174, ctx))
            self.assertEqual(ctx.pages, [Page.WIFI_CONNECTING])
            self.assertEqual(ctx.connections, [("Cafe", "")])

        self.ui.selected = WifiNetwork("Home", 80, 5180, True, True)
        screen = DarkWifiKeyboardScreen(self.panel, self.ui)
        screen.reset()
        screen.update()
        ctx = AsyncConnectContext()
        self._keyboard_tap(screen, "a", ctx)
        self._keyboard_tap(screen, "connect", ctx)
        self.assertEqual(ctx.pages, [Page.WIFI_CONNECTING])
        self.assertEqual(ctx.connections, [("Home", "a")])

    def test_wifi_keyboard_only_redraws_input_and_pressed_key(self) -> None:
        self.ui.selected = WifiNetwork("Home", 80, 5180, True, True)
        screen = DarkWifiKeyboardScreen(self.panel, self.ui)
        screen.reset()
        screen.update()
        self.panel.sent.clear()
        ctx = FakeContext()
        self._keyboard_tap(screen, "a", ctx)
        sent = self.panel.text()
        self.assertIn(b'"*"', sent)
        self.assertNotIn(b'"q"', sent)

    def test_wifi_keyboard_input_shift_symbols_and_connect(self) -> None:
        self.ui.selected = WifiNetwork("Home", 80, 5180, True, True)
        screen = DarkWifiKeyboardScreen(self.panel, self.ui)
        screen.reset()
        screen.update()
        sent = self.panel.text()
        self.assertIn(b'"WI-FI PASSWORD"', sent)
        self.assertIn(b'"Home(5G)"', sent)
        ctx = FakeContext()
        self._keyboard_tap(screen, "shift", ctx)
        self._keyboard_tap(screen, "h", ctx)
        self._keyboard_tap(screen, "i", ctx)
        self.assertEqual(screen._input, "HI")
        self._keyboard_tap(screen, "space", ctx)
        self._keyboard_tap(screen, "mode", ctx)
        self._keyboard_tap(screen, "1", ctx)
        self._keyboard_tap(screen, "!", ctx)
        self._keyboard_tap(screen, "del", ctx)
        self.assertEqual(screen._input, "HI 1")
        self._keyboard_tap(screen, "clear", ctx)
        self._keyboard_tap(screen, "mode", ctx)
        self._keyboard_tap(screen, "a", ctx)
        with patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.wifi_connect",
            return_value=(True, ""),
        ) as connect:
            self._keyboard_tap(screen, "connect", ctx)
            connect.assert_called_once_with("Home", "a")
        self.assertEqual(ctx.pages, [Page.WIFI_CONNECTING, Page.WIFI_SUCCEED])
        self.assertIsNone(self.ui.selected)
        ctx = FakeContext()
        self._keyboard_tap(screen, "cancel", ctx)
        self.assertEqual(ctx.pages, [Page.WIFI_LIST])

    def test_wifi_status_and_result_pages(self) -> None:
        for cls, expected in (
            (DarkWifiScanningScreen, b"Scanning networks..."),
            (DarkWifiConnectingScreen, b"Connecting to Wi-Fi..."),
        ):
            panel = FakePanel()
            screen = cls(panel)
            screen.reset()
            screen.update()
            self.assertEqual(screen.display_page, 1)
            sent = panel.text()
            self.assertIn(b'"WI-FI"', sent)
            self.assertIn(expected, sent)
            if cls is DarkWifiConnectingScreen:
                self.assertIn(b'"BACK"', sent)
                ctx = FakeContext()
                self.assertTrue(_tap(screen, 240, 236, ctx))
                self.assertEqual(ctx.pages, [Page.WIFI_LIST])

        self.ui.selected = WifiNetwork("Home", 80, 5180, True, True)
        panel = FakePanel()
        succeed = DarkWifiSucceedScreen(panel, self.ui)
        succeed.reset()
        succeed.update()
        self.assertIn(b'"WI-FI CONNECTED"', panel.text())
        self.assertIn(b'"OK"', panel.text())
        ctx = FakeContext()
        self.assertTrue(_tap(succeed, 240, 236, ctx))
        self.assertIsNone(self.ui.selected)
        self.assertEqual(ctx.pages, [Page.WIFI_LIST])
        self.assertTrue(succeed.handle_component(WifiSucceedWidget.OK, ctx))

        panel = FakePanel()
        failed = DarkWifiFailedScreen(panel)
        failed.reset()
        failed.update()
        self.assertIn(b'"WI-FI FAILED"', panel.text())
        self.assertIn(b'"Could not connect', panel.text())
        ctx = FakeContext()
        self.assertTrue(_tap(failed, 240, 236, ctx))
        self.assertEqual(ctx.pages, [Page.WIFI_LIST])


if __name__ == "__main__":
    unittest.main()
