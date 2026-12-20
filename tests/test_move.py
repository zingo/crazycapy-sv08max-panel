import unittest

from crazycapy_sv08max_panel.compat.sv08max.pages import (
    FilamentToolsWidget,
    MainWidget,
    MoveWidget,
    Page,
)
from crazycapy_sv08max_panel.config import UiConfig
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.screens.filament import FilamentScreen, FilamentToolsScreen
from crazycapy_sv08max_panel.screens.homing import HomingScreen
from crazycapy_sv08max_panel.screens.main import MainScreen
from crazycapy_sv08max_panel.screens.move import MoveScreen
from crazycapy_sv08max_panel.screens.move_error import MoveErrorScreen


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True


class FakeContext:
    def __init__(self) -> None:
        self.pages: list[Page] = []
        self.gcode: list[str] = []

    def show_page(self, page: Page) -> None:
        self.pages.append(page)

    def return_page(self) -> None:
        pass

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)


class MoveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.panel = FakePanel()
        self.ctx = FakeContext()
        self.state = PrinterState()

    def test_main_tools_opens_move(self):
        screen = MainScreen(self.panel, self.state, UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.MENU_TOOLS, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MOVE])

    def test_motor_button_matches_homed_axes(self):
        screen = MoveScreen(self.panel, self.state)
        self.state.homed_axes = "xyz"
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"b14.picc=40", sent)
        self.assertIn(b"b14.picc2=41", sent)
        self.panel.sent.clear()
        self.state.homed_axes = ""
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"b14.picc=42", sent)
        self.assertIn(b"b14.picc2=43", sent)

    def test_step_selection_pictures(self):
        screen = MoveScreen(self.panel, self.state)
        screen.handle_component(MoveWidget.STEP_10, self.ctx)
        sent = b"".join(self.panel.sent)
        self.assertIn(b"b3.picc=40", sent)
        self.assertIn(b"b4.picc=40", sent)
        self.assertIn(b"b5.picc=41", sent)
        self.assertIn(b"b17.picc=40", sent)
        self.assertIn(b"b5.picc2=41", sent)

    def test_steps_axes_and_z_clamp(self):
        self.state.position = (0.0, 0.0, 5.0)
        screen = MoveScreen(self.panel, self.state)
        screen.handle_component(MoveWidget.STEP_50, self.ctx)
        screen.handle_component(MoveWidget.X_PLUS, self.ctx)
        screen.handle_component(MoveWidget.Y_MINUS, self.ctx)
        screen.handle_component(MoveWidget.Z_MINUS, self.ctx)
        self.assertEqual(
            self.ctx.gcode,
            [
                "G91\nG1 X+50 F7800\nG90",
                "G91\nG1 Y-50 F7800\nG90",
                "G91\nG1 Z-5 F7800\nG90",
            ],
        )

    def test_move_and_filament_bottom_settings(self):
        move = MoveScreen(self.panel, self.state)
        self.assertTrue(move.handle_component(MoveWidget.MENU_SETTINGS, self.ctx))
        filament = FilamentToolsScreen(self.panel, self.state)
        self.assertTrue(
            filament.handle_component(FilamentToolsWidget.MENU_SETTINGS, self.ctx)
        )
        self.assertEqual(self.ctx.pages, [Page.SYSTEM, Page.SYSTEM])

    def test_extruder_tab_opens_filament_page(self):
        screen = MoveScreen(self.panel, self.state)
        self.assertTrue(screen.handle_component(121, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.FILAMENT])

    def test_filament_long_unload_requires_buffer(self):
        self.state.has_long_unload = False
        screen = FilamentToolsScreen(self.panel, self.state)
        self.assertTrue(screen.handle_component(7, self.ctx))
        self.assertEqual(self.ctx.gcode, [])
        self.assertIn("Buffer disabled", self.state.messages.current.text)
        self.state.has_long_unload = True
        self.assertTrue(screen.handle_component(7, self.ctx))
        self.assertEqual(self.ctx.gcode, ["BUFFER_LONG_UNLOAD_FILAMENT"])

    def test_filament_pages_send_same_commands(self):
        self.state.has_long_unload = True
        results = []
        for screen in (
            FilamentScreen(self.panel, self.state),
            FilamentToolsScreen(self.panel, self.state),
        ):
            ctx = FakeContext()
            for widget in (5, 6, 7):
                self.assertTrue(screen.handle_component(widget, ctx))
            results.append(ctx.gcode)
        self.assertEqual(results[0], results[1])
        self.assertEqual(
            results[0],
            ["LOAD_FILAMENT", "UNLOAD_FILAMENT", "BUFFER_LONG_UNLOAD_FILAMENT"],
        )

    def test_filament_tools_actions_and_navigation(self):
        screen = FilamentToolsScreen()
        self.assertTrue(screen.handle_component(5, self.ctx))
        self.assertTrue(screen.handle_component(6, self.ctx))
        self.assertTrue(screen.handle_component(7, self.ctx))
        self.assertTrue(screen.handle_component(120, self.ctx))
        self.assertTrue(screen.handle_component(100, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["LOAD_FILAMENT", "UNLOAD_FILAMENT", "BUFFER_LONG_UNLOAD_FILAMENT"],
        )
        self.assertEqual(self.ctx.pages, [Page.MOVE, Page.MAIN])

    def test_home_and_unlock(self):
        screen = MoveScreen(self.panel, self.state)
        screen.handle_component(MoveWidget.HOME_XY, self.ctx)
        screen.handle_component(MoveWidget.HOME_Z, self.ctx)
        screen.handle_component(MoveWidget.HOME_ALL, self.ctx)
        screen.handle_component(MoveWidget.UNLOCK, self.ctx)
        self.assertEqual(
            self.ctx.gcode, ["G28 X\nG28 Y", "G28 Z", "G28", "M84"]
        )
        self.assertEqual(self.ctx.pages, [Page.HOMING, Page.HOMING, Page.HOMING])

    def test_move_error_restart_firmware(self):
        self.state.move_error = "Move out of range"
        screen = MoveErrorScreen(self.panel, self.state)
        self.assertTrue(screen.handle_component(1, self.ctx))
        self.assertEqual(self.ctx.gcode, ["FIRMWARE_RESTART"])
        self.assertEqual(self.ctx.pages, [Page.STARTING])
        self.assertEqual(self.state.move_error, "")
        self.assertEqual(self.state.klippy_state, "startup")

    def test_move_error_back(self):
        self.state.move_error = "Move out of range"
        screen = MoveErrorScreen(self.panel, self.state)
        screen.update()
        self.assertIn(b'Move out of range', b"".join(self.panel.sent))
        self.assertTrue(screen.handle_component(0, self.ctx))
        self.assertEqual(self.state.move_error, "")
        self.assertEqual(self.ctx.pages, [Page.MOVE])

    def test_homing_page(self):
        screen = HomingScreen(self.panel)
        screen.update()
        self.assertIn(b"Homing, please wait", b"".join(self.panel.sent))


if __name__ == "__main__":
    unittest.main()
