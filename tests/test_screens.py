import unittest
from unittest.mock import patch

from crazycapy_sv08max_panel import __version__
from crazycapy_sv08max_panel.compat.sv08max.pages import (
    AboutWidget,
    CalibrationWidget,
    FanWidget,
    FilamentToolsWidget,
    LanguageWidget,
    MainWidget,
    MoveWidget,
    Page,
    SystemWidget,
    WifiListWidget,
)
from crazycapy_sv08max_panel.config import UiConfig
from crazycapy_sv08max_panel.moonraker.state import Heater, PrinterState
from crazycapy_sv08max_panel.panel.protocol import TERM, TouchEvent
from crazycapy_sv08max_panel.screens.about import AboutScreen, short_version
from crazycapy_sv08max_panel.screens.calibration import CalibrationScreen
from crazycapy_sv08max_panel.screens.fan import FanScreen
from crazycapy_sv08max_panel.screens.filament import (
    FilamentScreen,
    FilamentToolsScreen,
)
from crazycapy_sv08max_panel.screens.filament_error import FilamentErrorScreen
from crazycapy_sv08max_panel.screens.finish import FinishScreen
from crazycapy_sv08max_panel.screens.keypad import KeypadScreen
from crazycapy_sv08max_panel.screens.language import LanguageScreen
from crazycapy_sv08max_panel.screens.main import MainScreen
from crazycapy_sv08max_panel.screens.move import MoveScreen
from crazycapy_sv08max_panel.screens.operate import OperateScreen
from crazycapy_sv08max_panel.screens.pause_tip import PauseTipScreen
from crazycapy_sv08max_panel.screens.printing import PrintingScreen
from crazycapy_sv08max_panel.screens.settings import SettingsScreen
from crazycapy_sv08max_panel.screens.stop_confirm import StopConfirmScreen
from crazycapy_sv08max_panel.screens.stopping import StoppingScreen
from crazycapy_sv08max_panel.screens.temp_setup import (
    STOCK_PALETTE,
    TempSetupScreen,
)
from crazycapy_sv08max_panel.screens.theme_select import ThemeSelectScreen
from crazycapy_sv08max_panel.screens.widgets import TftWriter
from crazycapy_sv08max_panel.screens.wifi import WifiScreen
from crazycapy_sv08max_panel.screens.wifi_setup import (
    NetworkUi,
    WifiListScreen,
)
from crazycapy_sv08max_panel.themes.dark.main import MainScreen as DarkMainScreen
from crazycapy_sv08max_panel.themes.dark.move import MoveScreen as DarkMoveScreen
from crazycapy_sv08max_panel.themes.dark.operate import (
    OperateScreen as DarkOperateScreen,
)
from crazycapy_sv08max_panel.themes.dark.printing import (
    PrintingScreen as DarkPrintingScreen,
)
from crazycapy_sv08max_panel.themes.dark.temp_setup import (
    DARK_PALETTE,
)
from crazycapy_sv08max_panel.themes.dark.temp_setup import (
    TempSetupScreen as DarkTempSetupScreen,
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
        self.switched_to_stock = False
        self.return_target = Page.MAIN
        self.keypad_target: tuple[str, str, str] | None = None
        self.theme = "stock"
        self.calibrations: list[str] = []
        self.chamber_display = None
        self.state = None

    def show_page(self, page: Page) -> None:
        self.pages.append(page)

    def return_page(self) -> None:
        self.pages.append(self.return_target)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)

    def switch_to_stock(self) -> None:
        self.switched_to_stock = True

    def set_keypad_target(
        self, heater: str, range_key: str, label: str
    ) -> None:
        self.keypad_target = (heater, range_key, label)

    def set_theme(self, theme: str) -> None:
        self.theme = theme

    def start_calibration(self, action: str) -> None:
        self.calibrations.append(action)

    def set_chamber_display(self, selection: object) -> None:
        self.chamber_display = selection
        if self.state is not None:
            from crazycapy_sv08max_panel.chamber import normalize_selection

            self.state.chamber_selection = normalize_selection(selection)


class ScreenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.panel = FakePanel()
        self.ctx = FakeContext()

    def test_main_temperature_keypad(self):
        state = PrinterState()
        screen = MainScreen(self.panel, state, UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.NOZZLE_TEMP, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.TEMP_KEYPAD])
        self.assertIn(b'show.txt="0"', b"".join(self.panel.sent))

    def test_stock_main_graph_only_sends_on_change(self):
        state = PrinterState()
        screen = MainScreen(self.panel, state, UiConfig())
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"add s0.id,0,", sent)
        self.assertIn(b"add s0.id,1,", sent)
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])
        state.extruder = Heater(215.0, 215.0, 0.5)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"add s0.id,0,", sent)
        self.assertNotIn(b"add s0.id,1,", sent)
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"add s0.id,0,", sent)
        self.assertIn(b"add s0.id,1,", sent)

    def test_stock_main_target_has_no_power_wrap(self):
        state = PrinterState()
        state.has_chamber_heater = True
        state.extruder = Heater(218.4, 220.0, 0.62)
        state.bed = Heater(59.8, 60.0, 0.34)
        state.chamber = Heater(34.2, 40.0, 0.18)
        screen = MainScreen(self.panel, state, UiConfig())
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'extruder_temp.txt="218/"', sent)
        self.assertIn(b'extru_target.txt="220"', sent)
        self.assertIn(b'hot_bed_temp.txt="60/"', sent)
        self.assertIn(b'bed_target.txt="60"', sent)
        self.assertIn(b'chamber_temp.txt="34/"', sent)
        self.assertIn(b'chamber_target.txt="40"', sent)
        self.assertNotIn(b'62%', sent)
        self.assertNotIn(b'34%', sent)
        self.assertNotIn(b'18%', sent)
        self.assertIn(b'fill 414,107,35,1,', sent)
        self.assertIn(b'fill 414,162,19,1,', sent)
        self.assertIn(b'fill 414,217,10,1,', sent)

        self.panel.sent.clear()
        state.extruder = Heater(218.4, 220.0, 0.25)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'fill 414,107,14,1,', sent)
        self.assertNotIn(b'extruder_temp.txt=', sent)

    def test_main_chamber_without_heater_opens_popup(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.CHAMBER_TEMP, self.ctx))
        self.assertEqual(self.ctx.pages, [])
        self.assertTrue(screen.handle_touch(TouchEvent(0, 0, False), self.ctx))
        self.assertEqual(self.ctx.pages, [Page.CHAMBER_TIP])
        self.ctx = FakeContext()
        self.assertTrue(screen.handle_component(MainWidget.CHAMBER_TEMP, self.ctx))
        self.assertTrue(
            screen.handle_component_release(MainWidget.CHAMBER_TEMP, self.ctx)
        )
        self.assertEqual(self.ctx.pages, [Page.CHAMBER_TIP])

    def test_stock_chamber_short_press_modes(self):
        state = PrinterState()
        state.chamber = Heater(35.0, 40.0, 0.2)
        state.has_chamber_heater = True
        screen = MainScreen(self.panel, state, UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.CHAMBER_TEMP, self.ctx))
        self.assertEqual(self.ctx.pages, [])
        self.assertTrue(
            screen.handle_component_release(MainWidget.CHAMBER_TEMP, self.ctx)
        )
        self.assertEqual(self.ctx.pages, [Page.TEMP_KEYPAD])
        self.assertEqual(
            self.ctx.keypad_target, ("chamber_temp", "chamber", "Chamber")
        )
        self.ctx = FakeContext()
        printing = PrintingScreen(self.panel, PrinterState())
        self.assertTrue(printing.handle_component(8, self.ctx))
        self.assertEqual(self.ctx.pages, [])
        self.assertTrue(printing.handle_touch(TouchEvent(0, 0, False), self.ctx))
        self.assertEqual(self.ctx.pages, [Page.CHAMBER_TIP])

    def test_stock_main_and_printing_chamber_long_press(self):
        import asyncio

        state = PrinterState()
        for screen, press in (
            (
                MainScreen(self.panel, state, UiConfig()),
                lambda ctx: screen.handle_component(
                    MainWidget.CHAMBER_TEMP, ctx
                ),
            ),
            (
                PrintingScreen(self.panel, state),
                lambda ctx: screen.handle_component(8, ctx),
            ),
        ):
            ctx = FakeContext()

            async def hold():
                with patch(
                    "crazycapy_sv08max_panel.screens.press.LONG_PRESS_SECONDS",
                    0.02,
                ):
                    self.assertTrue(press(ctx))
                    self.assertEqual(ctx.pages, [])
                    await asyncio.sleep(0.05)
                self.assertEqual(ctx.pages, [Page.TEMP_SETUP])

            asyncio.run(hold())

    def test_temp_setup_palette_stock_and_dark(self):
        from crazycapy_sv08max_panel.theme import rgb565

        self.assertEqual(STOCK_PALETTE.bg, rgb565(57, 60, 65))
        self.assertEqual(STOCK_PALETTE.panel, rgb565(49, 48, 49))
        self.assertEqual(STOCK_PALETTE.border, rgb565(123, 121, 131))
        self.assertEqual(STOCK_PALETTE.accent, rgb565(0, 246, 255))
        self.assertEqual(STOCK_PALETTE.button, rgb565(98, 101, 106))
        self.assertEqual(STOCK_PALETTE.row, rgb565(49, 48, 49))
        state = PrinterState()
        stock = TempSetupScreen(self.panel, state)
        stock.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(f"fill 0,0,480,272,{STOCK_PALETTE.bg}".encode(), sent)
        self.panel.sent.clear()
        dark = DarkTempSetupScreen(self.panel, state)
        dark.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(f"fill 0,0,480,272,{DARK_PALETTE.bg}".encode(), sent)
        self.assertNotEqual(STOCK_PALETTE, DARK_PALETTE)

    def test_temp_setup_back_matches_files_style_and_returns(self):
        for cls, palette in (
            (TempSetupScreen, STOCK_PALETTE),
            (DarkTempSetupScreen, DARK_PALETTE),
        ):
            self.panel.sent.clear()
            state = PrinterState()
            screen = cls(self.panel, state)
            screen.update()
            x, y = self._button_center(screen, "back")
            self.assertEqual((x, y), (43, 24))
            sent = b"".join(self.panel.sent)
            self.assertIn(
                f"fill 8,10,70,28,{palette.button}".encode(), sent
            )
            self.assertIn(b'"BACK"', sent)
            ctx = FakeContext()
            self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
            self.assertEqual(ctx.pages, [Page.MAIN])

    def test_keypad_ok_uses_pending_heater_and_clamps(self):
        state = PrinterState()
        state.temp_ranges["extruder"] = (0.0, 310.0)
        state.temp_ranges["bed"] = (0.0, 110.0)
        screen = KeypadScreen(state)
        screen.configure("extruder", "extruder", "Nozzle")
        self.assertTrue(screen.handle_slider(0, 35, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=35"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])
        screen.configure("heater_bed", "bed", "Bed")
        self.assertTrue(screen.handle_slider(0, 500, self.ctx))
        self.assertEqual(
            self.ctx.gcode[-1],
            "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=110",
        )

    def test_main_navigation_buttons(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        screen.handle_component(MainWidget.LED, self.ctx)
        screen.handle_component(MainWidget.WIFI, self.ctx)
        self.assertEqual(self.ctx.pages, [Page.FAN_LED, Page.WIFI_DIALOG])

    def test_main_settings_opens_system(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.MENU_SETTINGS, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.SYSTEM])

    def test_file_menu_opens_files_on_all_stock_screens(self):
        state = PrinterState()
        cases = (
            (FanScreen(self.panel, state), FanWidget.MENU_FILES),
            (MoveScreen(self.panel, state), MoveWidget.MENU_FILES),
            (SettingsScreen(self.panel, state), SystemWidget.MENU_FILES),
            (LanguageScreen(self.panel, state), LanguageWidget.MENU_FILES),
            (CalibrationScreen(self.panel, state), CalibrationWidget.MENU_FILES),
            (
                WifiListScreen(self.panel, state, NetworkUi()),
                WifiListWidget.MENU_FILES,
            ),
            (
                FilamentToolsScreen(self.panel, state),
                FilamentToolsWidget.MENU_FILES,
            ),
        )
        for screen, widget in cases:
            ctx = FakeContext()
            self.assertTrue(screen.handle_component(widget, ctx))
            self.assertEqual(ctx.pages, [Page.FILES])

    def test_main_custom_canvas_draws_windows_and_controls(self):
        state = PrinterState()
        state.printer_name = "TestPrinter"
        state.extruder = Heater(215.0, 220.0, 0.72)
        state.bed = Heater(60.0, 60.0, 0.35)
        state.chamber = Heater(34.0, 40.0, 0.18)
        screen = DarkMainScreen(self.panel, state, UiConfig())
        self.assertEqual(screen.display_page, 1)
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        for value in (
            b'"Thermal"',
            b'"TestPrinter"',
            b'"FAN/"',
            b'"LIGHT"',
            b'"WIFI"',
            b'"-30m"',
            b'"-20m"',
            b'"-10m"',
            b'"now"',
            b'"Nozzle C"',
            b'"Bed C"',
            b'"Chamber C"',
            b'"Home"',
            b'"Move"',
            b'"Files"',
            b'"Setup"',
            b'"215"',
            b'"220"',
            b'"60"',
            b'"34"',
            b'"40"',
        ):
            self.assertIn(value, sent)
        self.assertIn(b"fill 71,70,71,4,", sent)

    def test_main_title_uses_mainsail_name_or_hostname_fallback(self):
        state = PrinterState()
        state.hostname = "test-host"
        screen = DarkMainScreen(self.panel, state, UiConfig())
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"test-host"', sent)
        self.panel.sent.clear()
        state.apply_printer_name("TestPrinter")
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"TestPrinter"', sent)

    def test_main_custom_touch_controls(self):
        state = PrinterState()
        screen = DarkMainScreen(self.panel, state, UiConfig())
        for point, expected in (
            ((30, 37), Page.MAIN),
            ((30, 101), Page.MOVE),
            ((30, 229), Page.SYSTEM),
            ((442, 61), Page.WIFI_DIALOG),
            ((442, 25), Page.FAN_LED),
        ):
            ctx = FakeContext()
            self.assertTrue(screen.handle_touch(TouchEvent(*point, True), ctx))
            self.assertEqual(ctx.pages, [expected])
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(30, 165, True), ctx))
        self.assertEqual(ctx.pages, [Page.FILES])
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(120, 54, True), ctx))
        self.assertEqual(ctx.pages, [Page.TEMP_KEYPAD])
        self.assertEqual(ctx.keypad_target, ("extruder", "extruder", "Nozzle"))
        self.assertIn(b'show.txt="0"', b"".join(self.panel.sent))
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(342, 54, True), ctx))
        self.assertEqual(ctx.pages, [])
        self.assertTrue(screen.handle_touch(TouchEvent(342, 54, False), ctx))
        self.assertEqual(ctx.pages, [Page.CHAMBER_TIP])
        self.assertFalse(screen.handle_touch(TouchEvent(342, 54, False), FakeContext()))
        self.assertFalse(screen.handle_touch(TouchEvent(250, 10, True), FakeContext()))

    def test_main_custom_updates_temps_power_and_graph(self):
        state = PrinterState()
        state.extruder = Heater(215.0, 220.0, 0.72)
        state.bed = Heater(60.0, 60.0, 0.35)
        state.chamber = Heater(34.0, 40.0, 0.18)
        screen = DarkMainScreen(self.panel, state, UiConfig())
        screen.update()
        self.assertEqual(screen._history[-1][1:], (215.0, 60.0, 34.0))
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])
        state.extruder = Heater(230.0, 230.0, 0.5)
        state.bed = Heater(70.0, 70.0, 0.6)
        state.chamber = Heater(45.0, 50.0, 0.9)
        screen._last_sample = 0.0
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"230"', sent)
        self.assertIn(b'"70"', sent)
        self.assertIn(b'"45"', sent)
        self.assertIn(b"fill 120,70,22,4,", sent)
        self.assertNotIn(b"fill 71,70,98,4,", sent)
        self.assertIn(b"line ", sent)
        self.assertEqual(screen._history[-1][1:], (230.0, 70.0, 45.0))

    def test_main_custom_graph_updates_each_second_and_scrolls_each_minute(self):
        from unittest.mock import patch

        state = PrinterState()
        state.extruder = Heater(215.0, 220.0, 0.72)
        screen = DarkMainScreen(self.panel, state, UiConfig())
        clock = "crazycapy_sv08max_panel.screens.press.time.monotonic"
        with patch(clock, return_value=1000.0):
            screen.update()
        state.extruder = Heater(216.0, 220.0, 0.72)
        self.panel.sent.clear()
        with patch(clock, return_value=1001.0):
            screen._sync_graph()
        sent = b"".join(self.panel.sent)
        self.assertNotIn(b"line 221,123,221,242", sent)
        self.assertIn(b"line ", sent)
        self.assertLess(len(screen._history), 180)
        self.panel.sent.clear()
        with patch(clock, return_value=1060.0):
            screen._sync_graph()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"line 221,123,221,242", sent)
        self.assertGreaterEqual(len(screen._history), 177)

    def test_main_history_continues_while_away_and_redraws_on_return(self):
        from unittest.mock import patch

        state = PrinterState()
        state.extruder = Heater(215.0, 220.0, 0.72)
        screen = DarkMainScreen(self.panel, state, UiConfig())
        clock = "crazycapy_sv08max_panel.screens.press.time.monotonic"
        with patch(clock, return_value=1000.0):
            screen.update()
        state.extruder = Heater(228.0, 230.0, 0.7)
        self.panel.sent.clear()
        with patch(clock, return_value=1030.0):
            self.assertTrue(screen.record_sample())
        self.assertEqual(self.panel.sent, [])
        screen.reset()
        state.extruder = Heater(229.0, 230.0, 0.7)
        with patch(clock, return_value=1031.0):
            screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"line 221,123,221,242", sent)
        self.assertEqual(screen._history[-1][1:], (229.0, 0.0, None))
        self.assertTrue(any(sample[1] == 228.0 for sample in screen._history))

    def test_main_slider_clamps_bed(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        self.assertTrue(screen.handle_slider(MainWidget.BED_TEMP, 500, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=100"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_fan_slider_and_light(self):
        state = PrinterState()
        state.fan_objects = ["fan", "fan_generic Chamber1"]
        state.fans = {"fan": 0.5, "fan_generic Chamber1": 0.25}
        state.led_object = "led Printer_Lights"
        screen = FanScreen(self.panel, state)
        self.assertTrue(screen.handle_slider(0, 75, self.ctx))
        self.assertTrue(screen.handle_slider(1, 50, self.ctx))
        self.assertTrue(screen.handle_component(FanWidget.SWITCH, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            [
                "M106 S191",
                "SET_FAN_SPEED FAN=Chamber1 SPEED=0.50",
                "SET_LED LED=Printer_Lights WHITE=1 SYNC=0 TRANSMIT=1",
            ],
        )

    def test_fan_toggles_all_detected_lights(self):
        state = PrinterState()
        state.light_objects = ["led Printer_Lights", "neopixel Case"]
        state.lights_on = False
        screen = FanScreen(self.panel, state)
        self.assertTrue(screen.handle_component(FanWidget.SWITCH, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            [
                "SET_LED LED=Printer_Lights WHITE=1 SYNC=0 TRANSMIT=1",
                "SET_LED LED=Case WHITE=1 SYNC=0 TRANSMIT=1",
            ],
        )

    def test_fan_hides_unused_stock_rows(self):
        state = PrinterState()
        state.fan_objects = ["fan", "fan_generic Chamber1"]
        screen = FanScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"vis t2,0", sent)
        self.assertIn(b"vis h2,0", sent)
        self.assertIn(b"vis n2,0", sent)
        self.assertIn(b"vis t6,0", sent)
        self.assertNotIn(b"vis t1,0", sent)
        self.panel.sent.clear()
        screen.update()
        self.assertNotIn(b"vis ", b"".join(self.panel.sent))

    def test_fan_bottom_navigation(self):
        screen = FanScreen(self.panel, PrinterState())
        self.assertTrue(screen.handle_component(FanWidget.MENU_MAIN, self.ctx))
        self.assertTrue(screen.handle_component(FanWidget.MENU_SETTINGS, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN, Page.SYSTEM])

    def test_printing_dashboard(self):
        state = PrinterState()
        state.filename = "part.gcode"
        state.print_duration = 60.0
        state.total_duration = 120.0
        state.estimated_total = 120.0
        state.progress = 50.0
        state.print_speed = 600.0
        state.print_speed_factor = 1.0
        state.extruder.temperature = 210.0
        state.extruder.target = 215.0
        screen = PrintingScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b't0.txt="part.gcode"', sent)
        self.assertIn(b't2.txt="1m/2m"', sent)
        self.assertIn(b't4.txt="10mm/s"', sent)
        self.assertIn(b't6.txt="50%"', sent)
        self.assertIn(b"j0.val=50", sent)
        self.assertIn(b'text14.txt="210/"', sent)
        self.assertIn(b'text15.txt="215"', sent)
        self.assertIn(b'extruder_temp.txt="210/"', sent)
        self.assertIn(b'extru_target.txt="215"', sent)

    def test_printing_message_panel(self):
        state = PrinterState()
        screen = PrintingScreen(self.panel, state)
        screen.show_message("Layer 3 of 100", "Klipper")
        sent = b"".join(self.panel.sent)
        self.assertIn(b"vis exp0,0", sent)
        self.assertIn(b"fill 29,45,310,160", sent)
        self.assertIn(b"Layer 3 of 100", sent)
        screen.clear_message()
        self.assertIn(b"vis exp0,1", b"".join(self.panel.sent))

    def test_dark_operate_draws_and_updates_cached(self):
        state = PrinterState()
        state.z_offset = 0.15
        state.flow_factor = 1.0
        state.print_speed_factor = 1.0
        state.print_speed = 600.0
        state.fans = {"fan": 0.5}
        screen = DarkOperateScreen(self.panel, state)
        self.assertEqual(screen.display_page, 1)
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"vis t0,0", sent)
        self.assertIn(b"fill 0,0,480,272,", sent)
        self.assertNotIn(b'"Z OFFSET (mm)"', sent)
        self.assertIn(b"xstr 386,40,80,10,1,", sent)
        self.assertIn(b"xstr 386,51,80,10,1,", sent)
        for value in (
            b'"BACK"',
            b'"ADJUST"',
            b'"RESET 100%"',
            b'"Z OFFSET"',
            b'"(mm)"',
            b'"FLOW 80-120%"',
            b'"SPEED 10-500%"',
            b'"SPEED"',
            b'"STANDBY"',
            b'"10mm/s"',
            b'"PAUSE"',
            b'"STOP"',
            b'"+0.15"',
            b'"100%"',
            b'"+25%"',
            b'"+10%"',
            b'"+5%"',
            b'"+1%"',
            b'"-1%"',
            b'"-5%"',
            b'"-10%"',
            b'"-25%"',
            b'"+0.5"',
            b'"+0.1"',
            b'"+0.01"',
            b'"-0.01"',
            b'"-0.1"',
            b'"-0.5"',
        ):
            self.assertIn(value, sent)
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])
        state.z_offset = 0.25
        state.flow_factor = 0.95
        state.print_speed_factor = 0.90
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"+0.25"', sent)
        self.assertIn(b'"95%"', sent)
        self.assertIn(b'"90%"', sent)
        self.assertIn(b'"9mm/s"', sent)
        self.assertNotIn(b"fill 0,0,480,272,", sent)

    def test_dark_operate_touch_and_components(self):
        state = PrinterState()
        state.flow_factor = 1.0
        state.print_speed_factor = 1.0
        state.fans = {"fan": 0.5}
        screen = DarkOperateScreen(self.panel, state)
        ctx = FakeContext()
        for y, step in (
            (72, "+0.5"),
            (101, "+0.1"),
            (130, "+0.01"),
            (185, "-0.01"),
            (214, "-0.1"),
            (243, "-0.5"),
        ):
            self.assertTrue(screen.handle_touch(TouchEvent(426, y, True), ctx))
            self.assertEqual(
                ctx.gcode[-1],
                f"SET_GCODE_OFFSET Z_ADJUST={step} MOVE=1",
            )
        self.assertTrue(screen.handle_touch(TouchEvent(343, 161, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M221 S120")
        self.assertTrue(screen.handle_touch(TouchEvent(37, 161, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M221 S80")
        self.assertTrue(screen.handle_touch(TouchEvent(73, 86, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M220 S90")
        self.assertTrue(screen.handle_touch(TouchEvent(343, 86, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M220 S125")
        self.assertTrue(screen.handle_touch(TouchEvent(343, 236, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M106 S191")
        self.assertTrue(screen.handle_touch(TouchEvent(37, 236, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M106 S64")
        self.assertTrue(screen.handle_touch(TouchEvent(324, 54, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M220 S100")
        self.assertTrue(screen.handle_touch(TouchEvent(324, 129, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M221 S100")
        self.assertTrue(screen.handle_touch(TouchEvent(324, 204, True), ctx))
        self.assertEqual(ctx.gcode[-1], "M106 S255")
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(40, 24, True), ctx))
        self.assertEqual(ctx.pages, [Page.MAIN])
        ctx = FakeContext()
        screen.handle_component(0, ctx)
        self.assertEqual(ctx.pages, [Page.MAIN])
        self.assertTrue(screen.handle_component(3, ctx))
        self.assertEqual(screen.z_step, 0.5)
        self.assertTrue(screen.handle_component(4, ctx))
        self.assertEqual(ctx.gcode[-1], "SET_GCODE_OFFSET Z_ADJUST=+0.5 MOVE=1")
        self.assertTrue(screen.handle_component(9, ctx))
        self.assertEqual(screen.percent_step, 25)
        self.assertTrue(screen.handle_component(11, ctx))
        self.assertEqual(ctx.gcode[-1], "M221 S120")
        state.print_state = "printing"
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(354, 20, True), ctx))
        self.assertEqual(ctx.gcode, ["PAUSE"])
        state.print_state = "paused"
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(354, 20, True), ctx))
        self.assertEqual(ctx.gcode, ["RESUME"])
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(431, 20, True), ctx))
        self.assertEqual(ctx.pages, [Page.IF_STOP])
        self.assertFalse(
            screen.handle_touch(TouchEvent(426, 72, False), FakeContext())
        )

    def test_dark_move_draws_and_updates_cached(self):
        state = PrinterState()
        state.position = (123.4, 210.2, 15.6)
        state.homed_axes = "xyz"
        screen = DarkMoveScreen(self.panel, state)
        self.assertEqual(screen.display_page, 1)
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"vis t0,0", sent)
        self.assertIn(b"fill 0,0,480,272,", sent)
        for value in (
            b'"Home"', b'"Move"', b'"Files"', b'"Setup"', b'"MOVE"',
            b'"HOMED: XYZ"', b'"X: 123.4"', b'"Y: 210.2"',
            b'"Z: 15.6"', b'"STEP mm"', b'"EXTRUDER"',
            b'"JOG XY + Z"', b'"X-"', b'"X+"', b'"Y+"', b'"Y-"',
            b'"HOME XY"', b'"ACTIONS"', b'"Z-"', b'"Z+"',
            b'"HOME Z"', b'"HOME ALL"', b'"GANTRY LEVEL"',
            b'"UNLOCK MOTORS"',
        ):
            self.assertIn(value, sent)
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])
        state.position = (124.5, 210.2, 15.6)
        state.homed_axes = ""
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"X: 124.5"', sent)
        self.assertIn(b'"NOT HOMED"', sent)
        self.assertNotIn(b'"X: 123.4"', sent)

    def test_dark_move_touch_and_components(self):
        state = PrinterState()
        state.position = (0.0, 0.0, 5.0)
        screen = DarkMoveScreen(self.panel, state)
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(248, 109, True), ctx))
        self.assertEqual(screen.step, 10)
        self.assertTrue(screen.handle_touch(TouchEvent(218, 193, True), ctx))
        self.assertEqual(ctx.gcode[-1], "G91\nG1 X+10 F7800\nG90")
        self.assertTrue(screen.handle_touch(TouchEvent(287, 148, True), ctx))
        self.assertEqual(ctx.gcode[-1], "G91\nG1 Z+10 F7800\nG90")
        self.assertTrue(screen.handle_touch(TouchEvent(287, 238, True), ctx))
        self.assertEqual(ctx.gcode[-1], "G91\nG1 Z-5 F7800\nG90")
        state.position = (0.0, 0.0, 0.0)
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(287, 238, True), ctx)
        self.assertEqual(ctx.gcode, [])
        state.position = (0.0, 0.0, 5.0)
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(287, 193, True), ctx)
        self.assertEqual(ctx.gcode, ["G28 Z"])
        self.assertEqual(ctx.pages, [Page.HOMING])
        self.assertGreater(screen.homing_started, 0.0)
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(402, 241, True), ctx)
        self.assertEqual(ctx.gcode, ["M84"])
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(402, 115, True), ctx)
        self.assertEqual(ctx.pages, [Page.FILAMENT])
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(402, 199, True), ctx)
        self.assertEqual(ctx.calibrations, ["gantry"])
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(402, 157, True), ctx)
        self.assertEqual(ctx.gcode, ["G28"])
        self.assertEqual(ctx.pages, [Page.HOMING])
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(30, 37, True), ctx)
        self.assertEqual(ctx.pages, [Page.MAIN])
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(30, 165, True), ctx)
        self.assertEqual(ctx.pages, [Page.FILES])
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(30, 229, True), ctx)
        self.assertEqual(ctx.pages, [Page.SYSTEM])
        ctx = FakeContext()
        screen.handle_component(MoveWidget.MENU_FILES, ctx)
        self.assertEqual(ctx.pages, [Page.FILES])
        ctx = FakeContext()
        screen.handle_component(MoveWidget.X_PLUS, ctx)
        self.assertEqual(ctx.gcode[-1], "G91\nG1 X+10 F7800\nG90")
        ctx = FakeContext()
        screen.handle_component(MoveWidget.UNLOCK, ctx)
        self.assertEqual(ctx.gcode, ["M84"])

    def test_dark_sidebar_navigation_consistent_on_main_and_move(self):
        state = PrinterState()
        screens = (
            DarkMainScreen(self.panel, state, UiConfig()),
            DarkMoveScreen(self.panel, state),
        )
        for screen in screens:
            screen.update()
            for point, expected in (
                ((30, 37), Page.MAIN),
                ((30, 101), Page.MOVE),
                ((30, 165), Page.FILES),
                ((30, 229), Page.SYSTEM),
            ):
                ctx = FakeContext()
                self.assertTrue(
                    screen.handle_touch(TouchEvent(*point, True), ctx)
                )
                screen.handle_touch(TouchEvent(*point, False), ctx)
                self.assertEqual(ctx.pages, [expected])

    def test_dark_sidebar_bitmaps_are_24x24(self):
        from crazycapy_sv08max_panel.themes.dark.common.nav import (
            _ICON_BITMAPS,
            NAV_BUTTONS,
        )

        self.assertEqual(
            set(_ICON_BITMAPS), {icon for _label, _action, icon in NAV_BUTTONS}
        )
        for rows in _ICON_BITMAPS.values():
            self.assertEqual(len(rows), 24)
            self.assertTrue(all(len(row) == 24 for row in rows))
            self.assertTrue(all(set(row) <= {"#", "."} for row in rows))

    def test_dark_sidebar_labels_draw_transparent(self):
        screen = DarkMainScreen(self.panel, PrinterState(), UiConfig())
        screen.update()
        sent = b"".join(self.panel.sent)
        for label in ("Home", "Move", "Files", "Setup"):
            self.assertIn(f'1,1,3,"{label}"'.encode(), sent)

    def test_dark_printing_dashboard_and_cached_updates(self):
        state = PrinterState()
        state.filename = "part.gcode"
        state.print_state = "printing"
        state.print_duration = 60.0
        state.total_duration = 120.0
        state.estimated_total = 120.0
        state.progress = 50.0
        state.print_speed = 600.0
        state.print_speed_factor = 1.0
        state.layer_current = 12
        state.layer_total = 298
        state.extruder = Heater(210.0, 215.0, 0.75)
        state.bed = Heater(60.0, 60.0, 0.35)
        state.chamber = Heater(35.0, 40.0, 0.2)
        screen = DarkPrintingScreen(self.panel, state)
        self.assertEqual(screen.display_page, 1)
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"vis t0,0", sent)
        self.assertIn(b"fill 0,0,480,272,", sent)
        for value in (
            b'"part.gcode"',
            b'"PRINTING"',
            b'"MESSAGES"',
            b'"Nozzle"',
            b'"Bed"',
            b'"Chamber"',
            b'"210"',
            b'"/ 215"',
            b'"60"',
            b'"/ 60"',
            b'"35"',
            b'"/ 40"',
            b'"10mm/s"',
            b'"1m/2m"',
            b'"12/298"',
            b'"50%"',
            b'"FANS"',
            b'"ADJUST"',
            b'"FILAMENT"',
            b'"PAUSE"',
            b'"STOP"',
            b'"WIFI"',
        ):
            self.assertIn(value, sent)
        self.assertIn(b"fill 11,235,229,18,", sent)
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])
        state.print_state = "paused"
        state.progress = 75.0
        state.extruder = Heater(220.0, 220.0, 0.1)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"PAUSED"', sent)
        self.assertIn(b'"RESUME"', sent)
        self.assertIn(b'"75%"', sent)
        self.assertIn(b'"220"', sent)
        self.assertIn(b"fill 240,235,115,18,", sent)
        self.assertIn(b"fill 411,101,39,3,", sent)
        self.assertNotIn(b"fill 0,0,480,272,", sent)

    def test_dark_printing_missing_chamber_and_messages(self):
        state = PrinterState()
        screen = DarkPrintingScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"X"', sent)
        self.assertIn(b'"/ X"', sent)
        self.assertIn(b'"No messages"', sent)
        self.panel.sent.clear()
        screen.show_message("Layer 3 of 100", "Klipper")
        sent = b"".join(self.panel.sent)
        self.assertIn(b"fill 11,85,380,110,", sent)
        self.assertIn(b"Layer 3 of 100", sent)
        self.assertNotIn(b"Klipper: Layer 3 of 100", sent)
        self.panel.sent.clear()
        screen.reset()
        screen.update()
        self.assertIn(b"Layer 3 of 100", b"".join(self.panel.sent))
        self.panel.sent.clear()
        screen.show_message("Layer 4/298 : PLA", "Display")
        sent = b"".join(self.panel.sent)
        self.assertIn(b"Layer 4/298 : PLA", sent)
        self.assertNotIn(b"Display: Layer", sent)
        self.panel.sent.clear()
        screen.clear_message()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"No messages"', sent)
        self.assertEqual(screen._message_lines, [])

    def test_dark_printing_touch_controls(self):
        state = PrinterState()
        state.print_state = "printing"
        screen = DarkPrintingScreen(self.panel, state)
        cases = (
            ((430, 80), Page.TEMP_KEYPAD),
            ((430, 125), Page.TEMP_KEYPAD),
            ((40, 20), Page.WIFI_DIALOG),
            ((123, 20), Page.FAN_LED),
            ((200, 20), Page.OPERATE),
            ((277, 20), Page.PAUSE_TIP),
            ((431, 20), Page.IF_STOP),
        )
        for point, expected in cases:
            ctx = FakeContext()
            self.assertTrue(
                screen.handle_touch(TouchEvent(*point, True), ctx)
            )
            self.assertEqual(ctx.pages, [expected], point)
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(430, 170, True), ctx))
        self.assertEqual(ctx.pages, [])
        self.assertTrue(screen.handle_touch(TouchEvent(430, 170, False), ctx))
        self.assertEqual(ctx.pages, [Page.CHAMBER_TIP])
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(354, 20, True), ctx))
        self.assertEqual(ctx.gcode, ["PAUSE"])
        state.print_state = "paused"
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(354, 20, True), ctx))
        self.assertEqual(ctx.gcode, ["RESUME"])
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(277, 20, True), ctx))
        self.assertEqual(ctx.pages, [Page.PRINT_FILAMENT])
        self.assertFalse(
            screen.handle_touch(TouchEvent(354, 20, False), FakeContext())
        )

    def test_dark_printing_slider_and_component(self):
        state = PrinterState()
        screen = DarkPrintingScreen(self.panel, state)
        self.assertTrue(screen.handle_slider(0, 250, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=250"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])
        state.print_state = "printing"
        self.assertTrue(screen.handle_component(3, self.ctx))
        self.assertEqual(self.ctx.gcode[-1], "PAUSE")

    def test_printing_layer_message_buffer_without_draw(self):
        screen = PrintingScreen(self.panel, PrinterState())
        screen.append_message("Layer 3/298 : PLA", "Display")
        self.assertEqual(screen._message_lines, ["Display: Layer 3/298 : PLA"])
        self.assertTrue(screen._redraw_message)
        self.assertEqual(self.panel.sent, [])

    def test_printing_message_survives_page_reentry(self):
        state = PrinterState()
        screen = PrintingScreen(self.panel, state)
        screen.show_message("Persistent message", "Klipper")
        screen.reset()
        self.panel.sent.clear()
        screen.update()
        self.assertIn(b"Persistent message", b"".join(self.panel.sent))

    def test_printing_layer_counter(self):
        state = PrinterState()
        state.layer_current = 12
        state.layer_total = 298
        screen = PrintingScreen(self.panel, state)
        screen.update()
        self.assertIn(b"12/298", b"".join(self.panel.sent))

    def test_printing_pause_stop(self):
        state = PrinterState()
        state.print_state = "printing"
        screen = PrintingScreen(self.panel, state)
        self.assertTrue(screen.handle_component(3, self.ctx))
        self.assertEqual(self.ctx.gcode, ["PAUSE"])
        state.print_state = "paused"
        screen.handle_component(3, self.ctx)
        self.assertEqual(self.ctx.gcode, ["PAUSE", "RESUME"])
        screen.handle_component(4, self.ctx)
        self.assertEqual(self.ctx.pages, [Page.IF_STOP])

    def test_printing_operate_and_filament_navigation(self):
        state = PrinterState()
        state.print_state = "printing"
        screen = PrintingScreen(self.panel, state)
        screen.handle_component(5, self.ctx)
        screen.handle_component(7, self.ctx)
        self.assertEqual(self.ctx.pages, [Page.OPERATE, Page.PAUSE_TIP])
        state.print_state = "paused"
        screen.handle_component(7, self.ctx)
        self.assertEqual(self.ctx.pages[-1], Page.PRINT_FILAMENT)

    def test_filament_actions_and_back(self):
        screen = FilamentScreen()
        self.assertTrue(screen.handle_component(5, self.ctx))
        self.assertTrue(screen.handle_component(6, self.ctx))
        self.assertTrue(screen.handle_component(7, self.ctx))
        self.assertTrue(screen.handle_component(8, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["LOAD_FILAMENT", "UNLOAD_FILAMENT", "BUFFER_LONG_UNLOAD_FILAMENT"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_operate_controls(self):
        state = PrinterState()
        state.flow_factor = 1.0
        state.print_speed_factor = 1.0
        screen = OperateScreen(self.panel, state)
        screen.handle_component(1, self.ctx)
        screen.handle_component(4, self.ctx)
        screen.handle_component(6, self.ctx)
        screen.handle_component(10, self.ctx)
        screen.handle_component(13, self.ctx)
        self.assertEqual(
            self.ctx.gcode,
            [
                "SET_GCODE_OFFSET Z_ADJUST=+0.01 MOVE=1",
                "M221 S99",
                "M220 S101",
            ],
        )

    def test_operate_back_and_pause_tip(self):
        self.assertTrue(OperateScreen(self.panel, PrinterState()).handle_component(0, self.ctx))
        self.assertTrue(PauseTipScreen().handle_component(0, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN, Page.MAIN])

    def test_stop_confirmation(self):
        screen = StopConfirmScreen()
        self.assertTrue(screen.handle_component(0, self.ctx))
        self.assertEqual(self.ctx.gcode, ["CANCEL_PRINT"])
        self.assertEqual(self.ctx.pages, [Page.STOPPING])
        self.assertTrue(screen.handle_component(1, self.ctx))

    def test_filament_error_messages(self):
        state = PrinterState()
        state.filament_error = "encoder"
        state.print_state = "paused"
        screen = FilamentErrorScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"Encoder sensor detected no filament movement", sent)
        self.assertTrue(screen.handle_component(0, self.ctx))
        self.assertEqual(state.filament_error, "")
        self.assertEqual(self.ctx.pages, [Page.PRINTING])

    def test_finish_summary_and_actions(self):
        state = PrinterState()
        state.filename = "part.gcode"
        state.total_duration = 125.0
        screen = FinishScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b't0.txt="part.gcode"', sent)
        self.assertIn(b't1.txt="2m"', sent)
        self.assertTrue(screen.handle_component(2, self.ctx))
        self.assertTrue(screen.handle_component(1, self.ctx))
        self.assertEqual(
            self.ctx.gcode, ['SDCARD_PRINT_FILE FILENAME="part.gcode"']
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN, Page.PRINTING])

    def test_stopping_page(self):
        screen = StoppingScreen(self.panel)
        screen.update()
        self.assertIn(b"Stopping, please wait", b"".join(self.panel.sent))

    def test_printing_fan_hotspot(self):
        screen = PrintingScreen(self.panel, PrinterState())
        self.assertTrue(screen.handle_component(2, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.FAN_LED])

    def test_printing_wifi_opens_dialog(self):
        screen = PrintingScreen(self.panel, PrinterState())
        self.assertTrue(screen.handle_component(6, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.WIFI_DIALOG])

    def test_printing_temperature_slider(self):
        state = PrinterState()
        screen = PrintingScreen(self.panel, state)
        self.assertTrue(screen.handle_slider(0, 250, self.ctx))
        self.assertEqual(
            self.ctx.gcode,
            ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=250"],
        )
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_wifi_ok_returns_main(self):
        screen = WifiScreen(self.panel)
        self.assertTrue(screen.handle_component(0, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.MAIN])

    def test_system_about_and_network(self):
        state = PrinterState()
        screen = SettingsScreen(self.panel, state)
        self.assertTrue(screen.handle_component(SystemWidget.ABOUT, self.ctx))
        self.assertTrue(screen.handle_component(SystemWidget.MENU_NETWORK, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.ABOUT, Page.WIFI_LIST])

    def test_system_calibration_opens_calibration_page(self):
        screen = SettingsScreen(self.panel, PrinterState())
        self.assertTrue(screen.handle_component(SystemWidget.CALIBRATION, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.CALIBRATION])

    def test_system_language_opens_language_page(self):
        screen = SettingsScreen(self.panel, PrinterState())
        self.assertTrue(screen.handle_component(SystemWidget.LANGUAGE, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.LANGUAGE])

    def test_language_back_and_navigation(self):
        screen = LanguageScreen(self.panel, PrinterState())
        self.assertTrue(screen.handle_component(LanguageWidget.BACK, self.ctx))
        self.assertTrue(screen.handle_component(LanguageWidget.MENU_MAIN, self.ctx))
        self.assertTrue(screen.handle_component(LanguageWidget.MENU_SETTINGS, self.ctx))
        self.assertEqual(
            self.ctx.pages, [Page.SYSTEM, Page.MAIN, Page.SYSTEM]
        )

    def test_system_theme_and_safe_actions(self):
        state = PrinterState()
        state.ui_theme = "dark"
        screen = SettingsScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b't1.txt="Jump to Stock\\rscreen code"', sent)
        self.assertIn(b't3.txt="Theme\\rdark"', sent)
        self.assertTrue(screen.handle_component(SystemWidget.STOCK, self.ctx))
        self.assertTrue(self.ctx.switched_to_stock)
        self.assertTrue(screen.handle_component(SystemWidget.RESET, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.THEME_SELECT])
        self.assertEqual(self.ctx.gcode, [])

    def test_about_versions(self):
        state = PrinterState()
        state.klipper_version = "v0.14.0-8-gf7e0207c-dirty"
        state.latest_klipper_version = "v0.14.0-8"
        state.moonraker_version = "v0.11.0-11-g73e8d79"
        state.demon_version = "v3.2.2-25-g8b686181"
        screen = AboutScreen(self.panel, state)
        self.assertEqual(screen.page.value, 5)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'b0.txt="OK"', sent)
        expected = (
            f"Panel: {__version__}\\r"
            "Current Klipper: 0.14.0-8\\r"
            "Latest Klipper: 0.14.0-8\\r"
            "Demon 3.2.2-25\\r"
            "Icons: Bootstrap Icons (MIT)\\r"
            "Update via Mainsail/Fluidd"
        )
        self.assertIn(f't0.txt="{expected}"'.encode(), sent)
        self.assertNotIn(b"TBD", sent)
        self.assertTrue(screen.handle_component(AboutWidget.OK, self.ctx))
        self.assertTrue(screen.handle_component(AboutWidget.UPDATE, self.ctx))
        self.assertIsNone(state.messages.current)
        self.assertEqual(self.ctx.pages, [Page.SYSTEM])
        self.assertEqual(self.ctx.gcode, [])

    def test_about_update_note_without_secondary_version(self):
        state = PrinterState()
        screen = AboutScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        expected = (
            f"Panel: {__version__}\\r"
            "Current Klipper: -\\r"
            "Latest Klipper: -\\r"
            "Icons: Bootstrap Icons (MIT)\\r"
            "Update via Mainsail/Fluidd"
        )
        self.assertIn(f't0.txt="{expected}"'.encode(), sent)

    def test_theme_select_lists_themes_and_switches_or_goes_back(self):
        from crazycapy_sv08max_panel.screens.theme_select import STOCK_PALETTE

        state = PrinterState()
        state.ui_theme = "dark"
        screen = ThemeSelectScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"vis t0,0", sent)
        self.assertIn(
            f"fill 0,0,480,272,{STOCK_PALETTE.bg}".encode(), sent
        )
        self.assertIn(b'"stock"', sent)
        self.assertIn(b'"dark  (current)"', sent)
        self.assertIn(b'"BACK"', sent)
        self.panel.sent.clear()
        screen.update()
        self.assertEqual(self.panel.sent, [])
        self.assertTrue(screen.handle_touch(TouchEvent(100, 80, True), self.ctx))
        self.assertEqual(self.ctx.theme, "stock")
        self.assertFalse(screen.handle_touch(TouchEvent(100, 80, False), self.ctx))
        self.ctx.return_target = Page.SYSTEM
        self.assertTrue(screen.handle_touch(TouchEvent(40, 24, True), self.ctx))
        self.assertEqual(self.ctx.pages, [Page.SYSTEM])

    def test_short_version(self):
        self.assertEqual(short_version("v0.14.0-8-gf7e0207c-dirty"), "0.14.0-8")
        self.assertEqual(short_version("v3.2.2-25-g8b686181"), "3.2.2-25")
        self.assertEqual(short_version(""), "-")
        self.assertEqual(short_version("unknown"), "unknown")

    def _sensor_state(self):
        state = PrinterState()
        state.temp_sensor_objects = [
            "temperature_host Host_CPU",
            "temperature_sensor Chamber_Base",
            "temperature_sensor Chamber_Top",
            "temperature_sensor Toolhead",
        ]
        state.temp_sensors = {
            "temperature_host Host_CPU": 45.2,
            "temperature_sensor Chamber_Base": 29.1,
            "temperature_sensor Chamber_Top": 31.1,
            "temperature_sensor Toolhead": 42.4,
        }
        return state

    def test_dark_main_shows_chamber_sensors_and_long_press_setup(self):
        state = self._sensor_state()
        screen = DarkMainScreen(self.panel, state, UiConfig())
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"Chamber"', sent)
        self.assertIn(b'"29"', sent)
        self.assertIn(b'"31"', sent)
        self.assertNotIn(b'"Chamber C"', sent)
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(342, 54, True), ctx))
        self.assertEqual(ctx.pages, [])
        self.assertTrue(screen.handle_touch(TouchEvent(342, 54, False), ctx))
        self.assertEqual(ctx.pages, [Page.CHAMBER_TIP])
        ctx = FakeContext()
        with patch(
            "crazycapy_sv08max_panel.screens.press.time.monotonic",
            side_effect=[100.0, 100.8],
        ):
            self.assertTrue(screen.handle_touch(TouchEvent(342, 54, True), ctx))
            self.assertEqual(ctx.pages, [])
            self.assertTrue(screen.handle_touch(TouchEvent(342, 54, False), ctx))
        self.assertEqual(ctx.pages, [Page.TEMP_SETUP])

    def test_dark_main_long_press_opens_setup_without_release(self):
        import asyncio

        state = self._sensor_state()
        screen = DarkMainScreen(self.panel, state, UiConfig())
        ctx = FakeContext()

        async def hold():
            with patch(
                "crazycapy_sv08max_panel.screens.press.LONG_PRESS_SECONDS",
                0.02,
            ):
                self.assertTrue(
                    screen.handle_touch(TouchEvent(342, 54, True), ctx)
                )
                self.assertEqual(ctx.pages, [])
                await asyncio.sleep(0.05)
            self.assertEqual(ctx.pages, [Page.TEMP_SETUP])

        asyncio.run(hold())

    def test_dark_printing_long_press_opens_setup_without_release(self):
        import asyncio

        state = self._sensor_state()
        screen = DarkPrintingScreen(self.panel, state)
        ctx = FakeContext()

        async def hold():
            with patch(
                "crazycapy_sv08max_panel.screens.press.LONG_PRESS_SECONDS",
                0.02,
            ):
                self.assertTrue(
                    screen.handle_touch(TouchEvent(430, 170, True), ctx)
                )
                self.assertEqual(ctx.pages, [])
                await asyncio.sleep(0.05)
            self.assertEqual(ctx.pages, [Page.TEMP_SETUP])

        asyncio.run(hold())

    def test_dark_main_manual_sensor_pair_and_title(self):
        state = self._sensor_state()
        state.chamber_selection = [
            "temperature_sensor Toolhead",
            "temperature_host Host_CPU",
        ]
        screen = DarkMainScreen(self.panel, state, UiConfig())
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"Tool+Host"', sent)
        self.assertIn(b'"42"', sent)
        self.assertIn(b'"45"', sent)
        self.assertEqual(screen._history[-1][1:], (0.0, 0.0, 42.4))

    def test_dark_printing_shows_chamber_sensors_and_long_press_setup(self):
        state = self._sensor_state()
        screen = DarkPrintingScreen(self.panel, state)
        screen.reset()
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"Chamber"', sent)
        self.assertIn(b'"29"', sent)
        self.assertIn(b'"31"', sent)
        self.assertNotIn(b'"/ X"', sent)
        ctx = FakeContext()
        with patch(
            "crazycapy_sv08max_panel.screens.press.time.monotonic",
            side_effect=[100.0, 100.8],
        ):
            self.assertTrue(screen.handle_touch(TouchEvent(430, 170, True), ctx))
            self.assertEqual(ctx.pages, [])
            self.assertTrue(screen.handle_touch(TouchEvent(430, 170, False), ctx))
        self.assertEqual(ctx.pages, [Page.TEMP_SETUP])

    def _row_center(self, screen, kind, name=None):
        for left, top, width, height, row_kind, row_name in screen._rows:
            if row_kind == kind and (name is None or row_name == name):
                return left + width // 2, top + height // 2
        self.fail(f"row not found: {kind} {name}")

    def _button_center(self, screen, action):
        for (left, top, width, height), button_action in screen._buttons:
            if button_action == action:
                return left + width // 2, top + height // 2
        self.fail(f"button not found: {action}")

    def test_temp_setup_numbers_select_auto_and_back(self):
        state = self._sensor_state()
        screen = TempSetupScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b"vis t0,0", sent)
        self.assertIn(b'"CHAMBER DISPLAY"', sent)
        self.assertIn(b'"Chamber Base"', sent)
        self.assertIn(b'"29 C"', sent)
        self.assertIn(b'"1"', sent)
        self.assertIn(b'"2"', sent)
        self.panel.sent.clear()
        state.temp_sensors["temperature_sensor Camber_Base"] = 55.0
        screen.update()
        self.assertEqual(self.panel.sent, [])
        ctx = FakeContext()
        ctx.state = state
        x, y = self._row_center(screen, "sensor", "temperature_sensor Chamber_Top")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        self.assertEqual(
            state.chamber_selection, ["temperature_sensor Chamber_Base"]
        )
        x, y = self._row_center(screen, "sensor", "temperature_sensor Toolhead")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        self.assertEqual(
            state.chamber_selection,
            [
                "temperature_sensor Chamber_Base",
                "temperature_sensor Toolhead",
            ],
        )
        x, y = self._row_center(screen, "sensor", "temperature_host Host_CPU")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        self.assertEqual(
            state.chamber_selection,
            [
                "temperature_sensor Chamber_Base",
                "temperature_sensor Toolhead",
            ],
        )
        x, y = self._button_center(screen, "auto")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        self.assertEqual(state.chamber_selection, "auto")
        x, y = self._button_center(screen, "back")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        self.assertEqual(ctx.pages, [Page.MAIN])

    def test_temp_setup_heater_row_and_empty_selection(self):
        state = self._sensor_state()
        state.has_chamber_heater = True
        state.chamber = Heater(210.0, 215.0, 0.5)
        screen = TempSetupScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"Chamber heater"', sent)
        self.assertIn(b'"210 / 215"', sent)
        ctx = FakeContext()
        ctx.state = state
        x, y = self._row_center(screen, "sensor", "temperature_sensor Toolhead")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        self.assertEqual(
            state.chamber_selection, ["temperature_sensor Toolhead"]
        )
        self.assertEqual(state.chamber_display_mode()[0], "sensors")
        x, y = self._row_center(screen, "heater")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        self.assertEqual(state.chamber_selection, "heater")
        self.assertEqual(state.chamber_display_mode(), ("heater", []))
        state.has_chamber_heater = False
        state.chamber = None
        state.chamber_selection = "auto"
        screen = TempSetupScreen(self.panel, state)
        screen.update()
        x, y = self._row_center(screen, "sensor", "temperature_sensor Chamber_Top")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        x, y = self._row_center(screen, "sensor", "temperature_sensor Chamber_Base")
        self.assertTrue(screen.handle_touch(TouchEvent(x, y, True), ctx))
        self.assertEqual(state.chamber_selection, [])
        self.assertEqual(state.chamber_display_mode(), ("sensors", []))

    def test_stock_pages_show_selected_chamber_sensors(self):
        state = self._sensor_state()
        MainScreen(self.panel, state, UiConfig()).update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"29"', sent)
        self.assertIn(b'"31"', sent)
        self.assertNotIn(b'"X/"', sent)
        self.panel.sent.clear()
        PrintingScreen(self.panel, state).update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'"29"', sent)
        self.assertIn(b'"31"', sent)
        self.assertNotIn(b'"X/"', sent)

    def test_writer_caches_and_resets(self):
        writer = TftWriter(self.panel)
        writer.text("t0", "hello")
        writer.text("t0", "hello")
        self.assertEqual(len(self.panel.sent), 1)
        writer.reset()
        writer.text("t0", "hello")
        self.assertEqual(len(self.panel.sent), 2)
        self.assertTrue(self.panel.sent[0].endswith(TERM))


if __name__ == "__main__":
    unittest.main()
