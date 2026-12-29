import unittest

from crazycapy_sv08max_panel.compat.sv08max.pages import (
    ChamberTipWidget,
    FanWidget,
    FilamentErrorWidget,
    FinishWidget,
    MoveErrorWidget,
    Page,
)
from crazycapy_sv08max_panel.moonraker.state import Heater, PrinterState
from crazycapy_sv08max_panel.panel.protocol import TouchEvent
from crazycapy_sv08max_panel.themes.dark import fan as dark_fan
from crazycapy_sv08max_panel.themes.dark import keypad as dark_keypad
from crazycapy_sv08max_panel.themes.dark.chamber_tip import (
    ChamberTipScreen as DarkChamberTipScreen,
)
from crazycapy_sv08max_panel.themes.dark.common.dialogs import (
    BUTTON_LEFT,
    BUTTON_ONE,
    BUTTON_RIGHT,
    center,
)
from crazycapy_sv08max_panel.themes.dark.fan import (
    FanScreen as DarkFanScreen,
)
from crazycapy_sv08max_panel.themes.dark.filament_error import (
    FilamentErrorScreen as DarkFilamentErrorScreen,
)
from crazycapy_sv08max_panel.themes.dark.finish import (
    FinishScreen as DarkFinishScreen,
)
from crazycapy_sv08max_panel.themes.dark.homing import (
    HomingScreen as DarkHomingScreen,
)
from crazycapy_sv08max_panel.themes.dark.keypad import (
    KeypadScreen as DarkKeypadScreen,
)
from crazycapy_sv08max_panel.themes.dark.move_error import (
    MoveErrorScreen as DarkMoveErrorScreen,
)
from crazycapy_sv08max_panel.themes.dark.stop_confirm import (
    StopConfirmScreen as DarkStopConfirmScreen,
)
from crazycapy_sv08max_panel.themes.dark.stopping import (
    StoppingScreen as DarkStoppingScreen,
)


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
        self.pages.append(Page.MAIN)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)


def _tap(
    screen: object, rect: tuple[int, int, int, int], ctx: FakeContext
) -> bool:
    x, y = center(rect)
    handle_touch = getattr(screen, "handle_touch")
    pressed = handle_touch(TouchEvent(x, y, True), ctx)
    handle_touch(TouchEvent(x, y, False), ctx)
    return bool(pressed)


class DarkSpecialScreenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.panel = FakePanel()
        self.ctx = FakeContext()

    def test_status_pages_draw_once_on_canvas(self) -> None:
        for screen, title, message in (
            (
                DarkStoppingScreen(self.panel),
                b'"STOPPING PRINT"',
                b'"Stopping, please wait..."',
            ),
            (
                DarkHomingScreen(self.panel),
                b'"HOMING"',
                b'"Homing, please wait..."',
            ),
        ):
            self.assertEqual(screen.display_page, 1)
            screen.reset()
            screen.update()
            sent = b"".join(self.panel.sent)
            self.assertIn(b"vis t0,0", sent)
            self.assertIn(title, sent)
            self.assertIn(message, sent)
            self.panel.sent.clear()
            screen.update()
            self.assertEqual(self.panel.sent, [])
            self.panel.sent.clear()

    def test_chamber_tip_confirms_with_touch_or_component(self) -> None:
        screen = DarkChamberTipScreen(self.panel)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"CHAMBER HEATER"', sent)
        self.assertIn(b"Chamber heater is not configured", sent)
        self.assertIn(b"Long-press the", sent)
        self.assertIn(b"config what to show", sent)
        self.assertTrue(_tap(screen, BUTTON_ONE, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN])
        self.assertTrue(screen.handle_component(ChamberTipWidget.YES, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN, Page.MAIN])

    def test_stop_confirm_cancel_and_stop(self) -> None:
        screen = DarkStopConfirmScreen(self.panel)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"STOP PRINTING"', sent)
        self.assertIn(b'"CANCEL"', sent)
        self.assertIn(b'"STOP"', sent)
        self.ctx = FakeContext()
        self.assertTrue(_tap(screen, BUTTON_LEFT, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN])
        self.assertEqual(self.ctx.gcode, [])
        self.ctx = FakeContext()
        self.assertTrue(_tap(screen, BUTTON_RIGHT, self.ctx))
        self.assertEqual(self.ctx.gcode, ["CANCEL_PRINT"])
        self.assertEqual(self.ctx.pages, [Page.STOPPING])
        self.assertTrue(screen.handle_component(1, self.ctx))
        self.assertEqual(self.ctx.pages[-1], Page.MAIN)

    def test_finish_summary_actions_and_cached_values(self) -> None:
        state = PrinterState()
        state.filename = "part.gcode"
        state.total_duration = 125.0
        screen = DarkFinishScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"PRINT FINISHED"', sent)
        self.assertIn(b'"part.gcode"', sent)
        self.assertIn(b'"2m"', sent)
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])
        self.ctx = FakeContext()
        self.assertTrue(_tap(screen, BUTTON_RIGHT, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN])
        self.ctx = FakeContext()
        self.assertTrue(_tap(screen, BUTTON_LEFT, self.ctx))
        self.assertEqual(
            self.ctx.gcode, ['SDCARD_PRINT_FILE FILENAME="part.gcode"']
        )
        self.assertEqual(self.ctx.pages, [Page.PRINTING])
        self.assertTrue(screen.handle_component(FinishWidget.DONE, self.ctx))
        self.assertEqual(self.ctx.pages[-1], Page.MAIN)

    def test_finish_reprint_without_file_warns(self) -> None:
        state = PrinterState()
        screen = DarkFinishScreen(self.panel, state)
        screen.update()
        self.assertTrue(screen.handle_component(FinishWidget.REPRINT, self.ctx))
        self.assertEqual(self.ctx.gcode, [])
        self.assertEqual(
            state.messages.current.text, "No file available to reprint"
        )

    def test_filament_error_confirm_returns_to_print_or_filament(self) -> None:
        state = PrinterState()
        state.filament_error = "encoder"
        state.print_state = "paused"
        screen = DarkFilamentErrorScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"FILAMENT ERROR"', sent)
        self.assertIn(b"Encoder sensor detected no filament movement", sent)
        self.assertTrue(_tap(screen, BUTTON_ONE, self.ctx))
        self.assertEqual(state.filament_error, "")
        self.assertEqual(self.ctx.pages, [Page.PRINTING])
        state.filament_error = "switch"
        state.print_state = "standby"
        screen.reset()
        screen.update()
        self.assertTrue(
            screen.handle_component(FilamentErrorWidget.CONFIRM, self.ctx)
        )
        self.assertEqual(self.ctx.pages[-1], Page.FILAMENT)

    def test_move_error_ok_and_restart(self) -> None:
        state = PrinterState()
        state.move_error = "Move out of range"
        screen = DarkMoveErrorScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"MOVE ERROR"', sent)
        self.assertIn(b'"Move out of range"', sent)
        self.assertTrue(_tap(screen, BUTTON_LEFT, self.ctx))
        self.assertEqual(state.move_error, "")
        self.assertEqual(self.ctx.pages, [Page.MOVE])
        state.move_error = "Move out of range"
        screen.reset()
        screen.update()
        self.assertTrue(screen.handle_component(MoveErrorWidget.RESTART, self.ctx))
        self.assertEqual(state.move_error, "")
        self.assertEqual(state.klippy_state, "startup")
        self.assertEqual(self.ctx.gcode, ["FIRMWARE_RESTART"])
        self.assertEqual(self.ctx.pages[-1], Page.STARTING)

    def test_keypad_sets_heater_with_clamped_input(self) -> None:
        state = PrinterState()
        state.temp_ranges["extruder"] = (0.0, 310.0)
        state.extruder = Heater(210.0, 210.0, 0.5)
        screen = DarkKeypadScreen(state, self.panel)
        self.assertFalse(screen.uses_stock_objects)
        screen.configure("extruder", "extruder", "Nozzle")
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"SET TEMPERATURE"', sent)
        self.assertIn(b"210", sent)
        for key in ("CLEAR", "3", "5", "5"):
            x, y = center(dark_keypad.KEY_RECTS[key])
            screen.handle_touch(TouchEvent(x, y, True), self.ctx)
            screen.handle_touch(TouchEvent(x, y, False), self.ctx)
        x, y = center(dark_keypad.KEY_RECTS["OK"])
        screen.handle_touch(TouchEvent(x, y, True), self.ctx)
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=35"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_keypad_backspace_cancel_and_slider(self) -> None:
        state = PrinterState()
        state.temp_ranges["extruder"] = (0.0, 310.0)
        screen = DarkKeypadScreen(state, self.panel)
        screen.configure("extruder", "extruder", "Nozzle")
        screen.reset()
        screen.update()
        for key in ("CLEAR", "2", "5", "DEL"):
            x, y = center(dark_keypad.KEY_RECTS[key])
            screen.handle_touch(TouchEvent(x, y, True), self.ctx)
            screen.handle_touch(TouchEvent(x, y, False), self.ctx)
        x, y = center(dark_keypad.KEY_RECTS["OK"])
        screen.handle_touch(TouchEvent(x, y, True), self.ctx)
        self.assertEqual(self.ctx.gcode[-1], "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=2")
        self.ctx = FakeContext()
        x, y = center(dark_keypad.KEY_RECTS["CANCEL"])
        screen.handle_touch(TouchEvent(x, y, True), self.ctx)
        self.assertEqual(self.ctx.pages, [Page.MAIN])
        self.ctx = FakeContext()
        self.assertTrue(screen.handle_slider(0, 500, self.ctx))
        self.assertEqual(self.ctx.gcode[-1], "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=310")
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_keypad_back_button_returns(self) -> None:
        state = PrinterState()
        screen = DarkKeypadScreen(state, self.panel)
        screen.configure("extruder", "extruder", "Nozzle")
        screen.reset()
        screen.update()
        self.assertIn(b'"BACK"', b"".join(self.panel.sent))
        self.assertTrue(_tap(screen, dark_keypad.BACK_RECT, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_keypad_nozzle_presets_use_load_temperatures(self) -> None:
        state = PrinterState()
        state.temp_ranges["extruder"] = (0.0, 310.0)
        screen = DarkKeypadScreen(state, self.panel)
        screen.configure("extruder", "extruder", "Nozzle")
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        for label in ("PLA 220", "PETG 235", "ABS 250", "ASA 250", "TPU 235"):
            self.assertIn(f'"{label}"'.encode(), sent)
        pla = next(item for item in screen._presets if item[1] == "PLA")
        self.assertTrue(_tap(screen, pla[0], self.ctx))
        self.assertEqual(screen._input, "220")
        self.assertTrue(_tap(screen, dark_keypad.KEY_RECTS["OK"], self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=220"],
        )

    def test_keypad_bed_presets(self) -> None:
        state = PrinterState()
        state.temp_ranges["bed"] = (0.0, 110.0)
        screen = DarkKeypadScreen(state, self.panel)
        screen.configure("heater_bed", "bed", "Bed")
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"COOL 35"', sent)
        self.assertIn(b'"NORMAL 60"', sent)
        normal = next(item for item in screen._presets if item[1] == "NORMAL")
        self.assertTrue(_tap(screen, normal[0], self.ctx))
        self.assertTrue(_tap(screen, dark_keypad.KEY_RECTS["OK"], self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=60"],
        )

    def test_keypad_chamber_presets_use_demon_values(self) -> None:
        state = PrinterState()
        state.temp_ranges["chamber"] = (0.0, 100.0)
        state.chamber = Heater(30.0, 30.0, 0.2)
        state.chamber_presets = {"PETG": 35, "ABS": 55}
        screen = DarkKeypadScreen(state, self.panel)
        screen.configure("chamber_temp", "chamber", "Chamber")
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"PETG 35"', sent)
        self.assertIn(b'"ABS 55"', sent)

    def test_fan_page_draws_fans_and_updates_cached(self) -> None:
        state = PrinterState()
        state.fan_objects = ["fan", "fan_generic Chamber1"]
        state.fans = {"fan": 0.5, "fan_generic Chamber1": 0.25}
        state.led_object = "led Printer_Lights"
        screen = DarkFanScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"FANS / LIGHT"', sent)
        self.assertIn(b'"BACK"', sent)
        self.assertIn(b'"Nozzle Fan"', sent)
        self.assertIn(b'"Chamber1"', sent)
        self.assertIn(b'"50%"', sent)
        self.assertIn(b'"25%"', sent)
        self.assertIn(b'"LIGHT OFF"', sent)
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])

    def test_stopping_shows_retry_status_and_back_button(self) -> None:
        state = PrinterState()
        state.print_state = "printing"
        state.stop_status = "Still stopping - retrying (attempt 2)..."
        screen = DarkStoppingScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"STOPPING PRINT"', sent)
        self.assertIn(b'"Still stopping - retrying (attempt 2)..."', sent)
        self.assertIn(b'"BACK"', sent)
        self.assertTrue(_tap(screen, BUTTON_ONE, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_fan_page_shows_only_detected_fans(self) -> None:
        state = PrinterState()
        state.fan_objects = [
            "fan",
            "fan_generic Chamber1",
            "fan_generic Chamber2",
        ]
        state.fans = {
            "fan": 0.75,
            "fan_generic Chamber1": 0.40,
            "fan_generic Chamber2": 0.15,
        }
        screen = DarkFanScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertEqual(len(screen._row_ys), 3)
        self.assertNotIn(b"Not configured", sent)
        self.assertIn(b'"Chamber2"', sent)

    def test_fan_page_touch_slider_light_and_navigation(self) -> None:
        state = PrinterState()
        state.fan_objects = ["fan", "fan_generic Chamber1"]
        state.fans = {"fan": 0.5, "fan_generic Chamber1": 0.25}
        state.led_object = "led Printer_Lights"
        screen = DarkFanScreen(self.panel, state)
        screen.update()
        y = screen._row_ys[0] + screen._row_height // 2
        x = dark_fan._TRACK_X + int(dark_fan._TRACK_W * 0.75)
        screen.handle_touch(TouchEvent(x, y, True), self.ctx)
        self.assertEqual(self.ctx.gcode, [])
        self.assertEqual(state.fans["fan"], 0.5)
        screen.handle_touch(TouchEvent(x, y, False), self.ctx)
        self.assertEqual(self.ctx.gcode, ["M106 S191"])
        self.assertEqual(state.fans["fan"], 0.75)
        y = screen._row_ys[1] + screen._row_height // 2
        x = dark_fan._TRACK_X + int(dark_fan._TRACK_W * 0.50)
        screen.handle_touch(TouchEvent(x, y, True), self.ctx)
        screen.handle_touch(TouchEvent(x, y, False), self.ctx)
        self.assertEqual(
            self.ctx.gcode[-1],
            "SET_FAN_SPEED FAN=Chamber1 SPEED=0.50",
        )
        self.assertTrue(_tap(screen, dark_fan._LIGHT_RECT, self.ctx))
        self.assertEqual(
            self.ctx.gcode[-1],
            "SET_LED LED=Printer_Lights WHITE=1 SYNC=0 TRANSMIT=1",
        )
        self.ctx = FakeContext()
        self.assertTrue(_tap(screen, dark_fan.BACK_RECT, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN])
        self.ctx = FakeContext()
        self.assertTrue(
            screen.handle_component(FanWidget.MENU_SETTINGS, self.ctx)
        )
        self.assertEqual(self.ctx.pages, [Page.SYSTEM])
        self.ctx = FakeContext()
        self.assertTrue(screen.handle_slider(0, 100, self.ctx))
        self.assertEqual(self.ctx.gcode, ["M106 S255"])


if __name__ == "__main__":
    unittest.main()
