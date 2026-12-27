import unittest

from crazycapy_sv08max_panel.compat.sv08max.pages import CalibrationWidget, Page
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.screens.calibration import CalibrationScreen


class FakePanel:
    def __init__(self):
        self.sent = []

    def send(self, data):
        self.sent.append(data)
        return True


class FakeContext:
    def __init__(self):
        self.pages = []
        self.calibrations = []

    def show_page(self, page):
        self.pages.append(page)

    def return_page(self):
        self.pages.append(Page.MAIN)

    def run_gcode(self, script):
        pass

    def start_calibration(self, action):
        self.calibrations.append(action)


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.panel = FakePanel()
        self.ctx = FakeContext()
        self.state = PrinterState()
        self.screen = CalibrationScreen(self.panel, self.state)

    def test_page_labels_and_unchecked_rows(self):
        self.screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b't0.txt="Eddy: use Mainsail/Fluidd"', sent)
        self.assertNotIn(b"TBD", sent)
        self.assertIn(b'b0.txt="Back"', sent)
        self.assertIn(b'b1.txt="Save"', sent)
        self.assertIn(b't1.txt="Gantry Level"', sent)
        self.assertIn(b't3.txt="Temp PID Calibration"', sent)
        self.assertIn(b"b2.picc=97", sent)
        self.assertIn(b"b3.picc=97", sent)

    def test_rows_start_actions_and_mark_success(self):
        self.screen.handle_component(CalibrationWidget.GANTRY, self.ctx)
        self.screen.handle_component(CalibrationWidget.VIBRATION, self.ctx)
        self.screen.handle_component(CalibrationWidget.PID, self.ctx)
        self.assertEqual(self.ctx.calibrations, ["gantry", "vibration", "pid"])
        self.screen.mark_success("gantry")
        self.screen.update()
        self.assertIn(b"b3.picc=96", b"".join(self.panel.sent))
        self.screen.mark_success("gantry")
        self.assertIn("gantry", self.screen.completed)

    def test_save_requires_result(self):
        self.screen.handle_component(CalibrationWidget.SAVE, self.ctx)
        self.assertEqual(self.ctx.calibrations, [])
        self.assertEqual(self.state.messages.current.text, "Nothing to save")
        self.screen.mark_success("gantry")
        self.screen.handle_component(CalibrationWidget.SAVE, self.ctx)
        self.assertEqual(self.ctx.calibrations, ["save"])

    def test_eddy_popup_mentions_demon_or_klipper(self):
        self.screen.handle_component(CalibrationWidget.EDDY, self.ctx)
        self.assertIn("Klipper Eddy setup guide", self.state.messages.current.text)
        self.state = PrinterState()
        self.state.has_demon = True
        self.screen = CalibrationScreen(self.panel, self.state)
        self.screen.handle_component(CalibrationWidget.EDDY, self.ctx)
        self.assertIn("Demon setup guide", self.state.messages.current.text)
        self.assertEqual(self.ctx.calibrations, [])

    def test_back_clears_marks(self):
        self.screen.mark_success("gantry")
        self.assertTrue(
            self.screen.handle_component(CalibrationWidget.BACK, self.ctx)
        )
        self.assertEqual(self.ctx.pages, [Page.SYSTEM])
        self.assertEqual(self.screen.completed, set())


if __name__ == "__main__":
    unittest.main()
