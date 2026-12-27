import unittest
from types import SimpleNamespace
from unittest.mock import patch

from crazycapy_sv08max_panel.compat.sv08max.pages import Page, WifiListWidget
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.network import WifiNetwork
from crazycapy_sv08max_panel.screens.wifi_setup import (
    NetworkUi,
    WifiDialogScreen,
    WifiFailedScreen,
    WifiKeyboardScreen,
    WifiListScreen,
    WifiSucceedScreen,
)


class FakePanel:
    def __init__(self):
        self.sent = []

    def send(self, data):
        self.sent.append(data)
        return True


class FakeContext:
    def __init__(self):
        self.pages = []
        self.gcode = []

    def show_page(self, page):
        self.pages.append(page)

    def return_page(self):
        self.pages.append(Page.MAIN)

    def run_gcode(self, script):
        self.gcode.append(script)


class WifiSetupTests(unittest.TestCase):
    def setUp(self):
        self.panel = FakePanel()
        self.ctx = FakeContext()
        self.ui = NetworkUi()

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_ssid", return_value="Home")
    @patch(
        "crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link",
        return_value="1000 Mbps full duplex",
    )
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4", return_value="192.0.2.5")
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_networks")
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_enabled", return_value=True)
    def test_list_draws_ip_and_rows(
        self, enabled, networks, ipv4, eth_link, ssid
    ):
        networks.return_value = [
            WifiNetwork("Home", 80, 5180, True, True),
            WifiNetwork("Cafe", 40, 2462, False, False),
        ]
        screen = WifiListScreen(self.panel, PrinterState(), self.ui)
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"t1.font=2", sent)
        self.assertIn(b"t2.font=2", sent)
        self.assertIn(b't1.txt="ETH IP: 192.0.2.5\\r1000 Mbps full duplex"', sent)
        self.assertIn(b't2.txt="WLAN IP: 192.0.2.5\\rHome"', sent)
        self.assertIn(b'wifi_0.txt="Home(5G)"', sent)
        self.assertIn(b'wifi_1.txt="Cafe(2.4G)"', sent)
        self.assertIn(b'text22.txt="Home(5G)"', sent)
        self.assertIn(b'text25.txt="Cafe(2.4G)"', sent)
        self.assertIn(b"q0.picc=73", sent)
        self.assertIn(b"q1.picc=55", sent)

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_enabled", return_value=True)
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_networks")
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link", return_value="")
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4", return_value="")
    def test_select_secure_opens_keyboard(self, ipv4, mac, networks, enabled):
        networks.return_value = [WifiNetwork("Home", 80, 5180, True, True)]
        screen = WifiListScreen(self.panel, PrinterState(), self.ui)
        screen.reset()
        screen.update()
        self.assertTrue(screen.handle_component(WifiListWidget.NETWORK_0, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.WIFI_KB])
        self.assertEqual(self.ui.selected.ssid, "Home")

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_connect", return_value=(True, ""))
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_enabled", return_value=True)
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_networks")
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link", return_value="")
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4", return_value="")
    def test_select_open_connects(self, ipv4, mac, networks, enabled, connect):
        networks.return_value = [WifiNetwork("Open", 50, 2462, False, False)]
        screen = WifiListScreen(self.panel, PrinterState(), self.ui)
        screen.reset()
        screen.update()
        screen.handle_component(WifiListWidget.NETWORK_0, self.ctx)
        self.assertEqual(self.ctx.pages, [Page.WIFI_CONNECTING, Page.WIFI_SUCCEED])
        connect.assert_called_once_with("Open", "")

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_connect", return_value=(False, "bad"))
    def test_keyboard_text_connects(self, connect):
        self.ui.selected = WifiNetwork("Home", 80, 5180, True, True)
        screen = WifiKeyboardScreen(self.panel, self.ui)
        screen.reset()
        screen.update()
        self.assertTrue(screen.handle_text("secret", self.ctx))
        self.assertEqual(self.ctx.pages, [Page.WIFI_CONNECTING, Page.WIFI_FAILED])
        connect.assert_called_once_with("Home", "secret")

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_connect", return_value=(True, ""))
    def test_keyboard_success_clears_selection(self, connect):
        self.ui.selected = WifiNetwork("Home", 80, 5180, True, True)
        screen = WifiKeyboardScreen(self.panel, self.ui)
        screen.reset()
        screen.update()
        screen.handle_text("secret", self.ctx)
        self.assertEqual(self.ctx.pages[-1], Page.WIFI_SUCCEED)
        self.assertIsNone(self.ui.selected)

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.forget_wifi_connection", return_value=True)
    def test_forget_confirm_screen(self, forget):
        self.ui.forget_ssid = "Home"
        self.ui.forget_uuid = "uuid-1"
        self.ui.forget_active = True
        self.ui.dialog_mode = "forget"
        screen = WifiDialogScreen(self.panel, PrinterState(), self.ui)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'b1.txt="Forget"', sent)
        self.assertIn(b'b2.txt="Cancel"', sent)
        self.assertIn(b"Forget saved Wi-Fi?", sent)
        self.assertIn(b"disconnect it", sent)
        self.assertTrue(screen.handle_component(1, self.ctx))
        forget.assert_called_once_with("uuid-1")
        self.assertTrue(self.ui.reload)
        self.assertEqual(self.ctx.pages, [Page.WIFI_LIST])

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.saved_wifi_connections")
    def test_long_press_opens_forget(self, saved):
        from crazycapy_sv08max_panel.network import SavedWifi
        saved.return_value = [SavedWifi("uuid-1", "Home", True)]
        screen = WifiListScreen(self.panel, PrinterState(), self.ui)
        screen.networks = [WifiNetwork("Home", 80, 5180, True, True)]
        with patch(
            "crazycapy_sv08max_panel.screens.wifi_setup.time.monotonic",
            side_effect=[10.0, 11.0],
        ):
            screen.handle_touch(SimpleNamespace(pressed=True, x=100, y=140), self.ctx)
            screen.handle_touch(SimpleNamespace(pressed=False, x=100, y=140), self.ctx)
        self.assertEqual(self.ctx.pages, [Page.WIFI_DIALOG])
        self.assertEqual(self.ui.forget_uuid, "uuid-1")
        self.assertTrue(screen._suppress_next_click)
        self.assertTrue(screen.handle_component(WifiListWidget.NETWORK_0, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.WIFI_DIALOG])

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_signal", return_value="-49 dBm")
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_ssid", return_value="Home")
    @patch(
        "crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link",
        return_value="1000 Mbps full duplex",
    )
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4", return_value="192.0.2.5")
    def test_info_dialog_buttons(self, ipv4, link, ssid, signal):
        self.ui.dialog_mode = "info"
        screen = WifiDialogScreen(self.panel, PrinterState(), self.ui)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'b2.txt="Setup"', sent)
        self.assertIn(b'b1.txt="Back"', sent)
        self.assertIn(b"ETH IP: 192.0.2.5", sent)
        self.assertIn(b"SSID: Home", sent)
        self.assertTrue(screen.handle_component(2, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.WIFI_LIST])
        self.assertTrue(screen.handle_component(1, self.ctx))
        self.assertEqual(self.ctx.pages[-1], Page.MAIN)

    def test_keyboard_cancel_and_result_pages(self):
        screen = WifiKeyboardScreen(self.panel, self.ui)
        self.assertTrue(screen.handle_component(1, self.ctx))
        self.assertTrue(
            WifiSucceedScreen(self.panel, self.ui).handle_component(0, self.ctx)
        )
        self.assertTrue(
            WifiFailedScreen(self.panel).handle_component(0, self.ctx)
        )
        self.assertEqual(self.ctx.pages, [Page.WIFI_LIST, Page.WIFI_LIST, Page.WIFI_LIST])

    @patch("crazycapy_sv08max_panel.screens.wifi_setup.set_wifi_enabled", return_value=False)
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_enabled", return_value=True)
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.wifi_networks", return_value=[])
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.ethernet_link", return_value="")
    @patch("crazycapy_sv08max_panel.screens.wifi_setup.interface_ipv4", return_value="")
    def test_switch_failure_keeps_state(self, ipv4, mac, networks, enabled, set_enabled):
        screen = WifiListScreen(self.panel, PrinterState(), self.ui)
        screen.reset()
        screen.update()
        self.assertTrue(screen.handle_component(WifiListWidget.SWITCH, self.ctx))
        set_enabled.assert_called_once_with(False)


if __name__ == "__main__":
    unittest.main()
