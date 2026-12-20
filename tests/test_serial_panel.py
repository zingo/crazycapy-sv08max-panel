import unittest
from unittest.mock import patch

from crazycapy_sv08max_panel.panel.protocol import TERM
from crazycapy_sv08max_panel.panel.serial import Panel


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
    def make_panel(self, fast_baud=512000):
        panel = Panel("/dev/ttyS4", 115200, None, fast_baud=fast_baud)
        panel._wait = lambda seconds: True
        return panel

    def test_handshake_switches_to_fast_baud(self):
        panel = self.make_panel()
        ser = FakeSerial()
        self.assertEqual(panel._handshake(ser), 512000)
        self.assertEqual(ser.baudrate, 512000)
        self.assertIn((115200, b"baud=512000" + TERM), ser.writes)
        self.assertEqual(panel._current_baud, 512000)

    def test_handshake_falls_back_to_base_baud(self):
        panel = self.make_panel()
        ser = FakeSerial()
        results = iter((True, False, True))
        panel._connect = lambda serial_obj, rate: next(results)
        self.assertEqual(panel._handshake(ser), 115200)
        self.assertEqual(panel._current_baud, 115200)
        self.assertIn((115200, b"baud=512000" + TERM), ser.writes)
        self.assertIn((512000, b"baud=115200" + TERM), ser.writes)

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
