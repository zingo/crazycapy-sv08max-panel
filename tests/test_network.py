import subprocess
import unittest
from unittest.mock import patch

from crazycapy_sv08max_panel.network import (
    forget_wifi_connection,
    parse_wifi_list,
    saved_wifi_connections,
    set_wifi_enabled,
    wifi_connect,
    wifi_enabled,
    wifi_networks,
)


class NetworkTests(unittest.TestCase):
    def test_parse_escaped_and_secure_networks(self):
        output = "\n".join(
            [
                "no:Cafe\\:Guest:55:2462 MHz:WPA2",
                "yes:Home:70:5180 MHz:WPA2 WPA3",
                "no:Open:40:2412 MHz:--",
                "no:Home:30:2462 MHz:WPA2",
                "no::10:2462 MHz:WPA2",
            ]
        )
        networks = parse_wifi_list(output)
        self.assertEqual([n.ssid for n in networks], ["Home", "Cafe:Guest", "Open"])
        self.assertTrue(networks[0].active)
        self.assertEqual(networks[0].signal, 70)
        self.assertEqual(networks[0].band, "5G")
        self.assertTrue(networks[1].secure)
        self.assertFalse(networks[2].secure)
        self.assertEqual(networks[2].band, "2.4G")

    @patch("crazycapy_sv08max_panel.network.subprocess.run")
    def test_wifi_networks_uses_nmcli(self, run):
        run.return_value = subprocess.CompletedProcess(
            [], 0, "yes:Home:80:2462 MHz:WPA2\n", ""
        )
        networks = wifi_networks(rescan=True)
        self.assertEqual(len(networks), 1)
        command = run.call_args.args[0]
        self.assertIn("--rescan", command)
        self.assertIn("yes", command)

    @patch("crazycapy_sv08max_panel.network.subprocess.run")
    def test_saved_wifi_connections(self, run):
        run.return_value = subprocess.CompletedProcess(
            [],
            0,
            "e082:MrAndersen5G:802-11-wireless:yes\n"
            "d7ff:ZYIPTest:802-11-wireless:no\n"
            "8438:Wired connection 1:802-3-ethernet:yes\n",
            "",
        )
        saved = saved_wifi_connections()
        self.assertEqual([item.name for item in saved], ["MrAndersen5G", "ZYIPTest"])
        self.assertTrue(saved[0].active)
        self.assertFalse(saved[1].active)

    @patch("crazycapy_sv08max_panel.network.subprocess.run")
    def test_forget_wifi_connection(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, "", "")
        self.assertTrue(forget_wifi_connection("e082"))
        command = run.call_args.args[0]
        self.assertEqual(command, ["nmcli", "connection", "delete", "uuid", "e082"])

    @patch("crazycapy_sv08max_panel.network.subprocess.run")
    def test_wifi_enabled_states(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, "enabled\n", "")
        self.assertTrue(wifi_enabled())
        run.return_value = subprocess.CompletedProcess([], 0, "disabled\n", "")
        self.assertFalse(wifi_enabled())
        run.side_effect = OSError
        self.assertIsNone(wifi_enabled())

    @patch("crazycapy_sv08max_panel.network.subprocess.run")
    def test_set_wifi_enabled(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, "", "")
        self.assertTrue(set_wifi_enabled(False))
        self.assertEqual(run.call_args.args[0][-1], "off")

    @patch("crazycapy_sv08max_panel.network.subprocess.run")
    def test_wifi_connect_builds_safe_argv(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, "", "")
        ok, message = wifi_connect("My WiFi", "p@ss word")
        self.assertTrue(ok)
        self.assertEqual(message, "")
        command = run.call_args.args[0]
        self.assertIn("My WiFi", command)
        self.assertIn("p@ss word", command)
        self.assertEqual(command[-2:], ["ifname", "wlan0"])

    def test_wifi_connect_rejects_nul(self):
        ok, message = wifi_connect("Home", "bad\x00pass")
        self.assertFalse(ok)
        self.assertIn("Invalid", message)

    @patch("crazycapy_sv08max_panel.network.subprocess.run")
    def test_wifi_connect_failure_message(self, run):
        run.return_value = subprocess.CompletedProcess(
            [], 4, "", "Error: Connection activation failed.\n"
        )
        ok, message = wifi_connect("Home", "bad")
        self.assertFalse(ok)
        self.assertIn("Connection activation failed", message)


if __name__ == "__main__":
    unittest.main()
