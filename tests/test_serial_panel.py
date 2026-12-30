import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from crazycapy_sv08max_panel import __version__
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.panel.protocol import TERM
from crazycapy_sv08max_panel.panel.serial import Panel
from crazycapy_sv08max_panel.system_info import (
    local_demon_info,
    local_klipper_info,
)
from crazycapy_sv08max_panel.themes import load_theme_palette


class FakeSerial:
    def __init__(self):
        self.baudrate = 115200
        self.timeout = 0.1
        self.writes = []
        self._pending = []

    def reset_input_buffer(self):
        self._pending.clear()

    def write(self, data):
        self.writes.append((self.baudrate, data))
        if data == b"connect" + TERM:
            self._pending.append(b"comok 2,1073-0,TJC4827X243_011C,159,10201,EED\xff\xff\xff")
        return len(data)

    def flush(self):
        pass

    def read(self, size):
        if self._pending:
            return self._pending.pop(0)
        return b""


class PanelSerialTests(unittest.TestCase):
    def make_panel(self, fast_baud=512000, state=None):
        panel = Panel(
            "/dev/ttyS4", 115200, None, fast_baud=fast_baud, state=state
        )
        panel._wait = lambda seconds: True
        panel._local_started = True
        panel._local_versions = ("Klipper", "", False, "")
        panel._local_ready.set()
        return panel

    def test_handshake_switches_to_fast_baud(self):
        panel = self.make_panel()
        ser = FakeSerial()
        self.assertEqual(panel._handshake(ser), 512000)
        self.assertEqual(ser.baudrate, 512000)
        self.assertIn((115200, b"baud=512000" + TERM), ser.writes)
        baud_index = next(
            i
            for i, (rate, data) in enumerate(ser.writes)
            if rate == 115200 and data == b"baud=512000" + TERM
        )
        splash = b"".join(
            data for rate, data in ser.writes[:baud_index] if rate == 115200
        )
        self.assertIn(b"page 1" + TERM, splash)
        self.assertIn(b"vis t0,0" + TERM, splash)
        self.assertIn(b"sendxy=1" + TERM, splash)
        self.assertNotIn(b"sendxy=0" + TERM, splash)
        self.assertIn(b'"Crazy Capy SV08Max Panel"', splash)
        self.assertIn(b'"Starting..."', splash)
        self.assertIn(
            f'"Panel v{__version__} | Theme: dark"'.encode(), splash
        )
        self.assertIn(b'"Klipper: ..."', splash)
        self.assertIn(b'"Demon Tools: not installed"', splash)
        self.assertEqual(panel._current_baud, 512000)

    def test_splash_reports_theme_klipper_and_demon_versions(self):
        state = PrinterState()
        state.ui_theme = "dark"
        state.klipper_version = "v0.14.0-18-gf80637c2-dirty"
        state.demon_version = "v3.2.2-29-gb96a85a8"
        state.has_demon = True
        panel = self.make_panel(state=state)
        ser = FakeSerial()
        panel._show_startup_screen(ser)
        splash = ser.writes[-1][1]
        self.assertIn(
            f'"Panel v{__version__} | Theme: dark"'.encode(), splash
        )
        self.assertIn(
            b'"Klipper: v0.14.0-18-gf80637c2-dirty"', splash
        )
        self.assertIn(
            b'"Demon Tools: v3.2.2-29-gb96a85a8"', splash
        )

    def test_splash_kalico_and_missing_demon_and_live_update(self):
        state = PrinterState()
        state.ui_theme = "stock"
        panel = self.make_panel(state=state)
        ser = FakeSerial()
        panel._show_startup_screen(ser)
        splash = ser.writes[-1][1]
        self.assertIn(
            f'"Panel v{__version__} | Theme: stock"'.encode(), splash
        )
        self.assertIn(b'"Klipper: ..."', splash)
        self.assertIn(b'"Demon Tools: not installed"', splash)
        panel._ser = ser
        state.klipper_version = "v0.13.0-42-kalico"
        state.has_demon = False
        before = len(ser.writes)
        panel.update_splash()
        self.assertEqual(len(ser.writes), before + 1)
        update = ser.writes[-1][1]
        self.assertIn(b'"Kalico: v0.13.0-42-kalico"', update)
        self.assertIn(b'"Demon Tools: not installed"', update)
        panel.update_splash()
        self.assertEqual(len(ser.writes), before + 1)

    def test_splash_uses_theme_palette(self):
        state = PrinterState()
        state.ui_theme = "industrial"
        palette = load_theme_palette("industrial")
        panel = self.make_panel(state=state)
        ser = FakeSerial()
        panel._show_startup_screen(ser)
        splash = ser.writes[-1][1]
        self.assertIn(
            f"fill 0,0,480,272,{palette['bg']}".encode(), splash
        )
        self.assertIn(
            f"fill 8,8,464,40,{palette['panel']}".encode(), splash
        )
        self.assertIn(
            f"fill 8,8,464,1,{palette['border']}".encode(), splash
        )
        self.assertIn(
            f"xstr 20,92,440,24,2,{palette['accent']},{palette['bg']}".encode(),
            splash,
        )

    def test_handshake_falls_back_to_base_baud(self):
        panel = self.make_panel()
        ser = FakeSerial()
        results = iter((True, False, True))
        panel._connect = lambda serial_obj, rate: next(results)
        self.assertEqual(panel._handshake(ser), 115200)
        self.assertEqual(panel._current_baud, 115200)
        self.assertIn((115200, b"baud=512000" + TERM), ser.writes)
        self.assertIn((512000, b"baud=115200" + TERM), ser.writes)

    def test_splash_uses_local_versions_immediately(self):
        state = PrinterState()
        state.ui_theme = "dark"
        panel = self.make_panel(state=state)
        panel._local_versions = (
            "Kalico",
            "v0.13.0-42-gabc",
            True,
            "v3.2.2-29-gdef",
        )
        ser = FakeSerial()
        panel._show_startup_screen(ser)
        splash = ser.writes[-1][1]
        self.assertIn(b'"Kalico: v0.13.0-42-gabc"', splash)
        self.assertIn(b'"Demon Tools: v3.2.2-29-gdef"', splash)

    def test_local_version_detection_without_git(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            self.assertEqual(local_klipper_info(home), ("Klipper", ""))
            self.assertEqual(local_demon_info(home), (False, ""))
            settings = (
                home
                / "printer_data"
                / "config"
                / "Demon_User_Files"
                / "demon_user_settings_v3.1.2.cfg"
            )
            settings.parent.mkdir(parents=True)
            settings.write_text(
                'variable_demon_version: "3.1.2"\n', encoding="utf-8"
            )
            self.assertEqual(local_demon_info(home), (True, "3.1.2"))

    def test_restore_returns_to_base_baud_and_disables_raw_touch(self):
        panel = self.make_panel()
        panel._current_baud = 512000
        ser = FakeSerial()
        with patch("crazycapy_sv08max_panel.panel.serial.time.sleep"):
            panel._restore_base(ser)
        self.assertEqual(ser.baudrate, 115200)
        self.assertIn((512000, b"sendxy=0" + TERM), ser.writes)
        self.assertIn((512000, b"baud=115200" + TERM), ser.writes)
        self.assertEqual(panel._current_baud, 115200)


if __name__ == "__main__":
    unittest.main()
