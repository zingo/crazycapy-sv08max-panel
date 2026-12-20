import unittest

from crazycapy_sv08max_panel import __version__
from crazycapy_sv08max_panel.compat.sv08max.pages import (
    AboutWidget,
    FanWidget,
    LanguageWidget,
    MainWidget,
    Page,
    SystemWidget,
)
from crazycapy_sv08max_panel.config import UiConfig
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.panel.protocol import TERM
from crazycapy_sv08max_panel.screens.about import AboutScreen, short_version
from crazycapy_sv08max_panel.screens.fan import FanScreen
from crazycapy_sv08max_panel.screens.filament import FilamentScreen
from crazycapy_sv08max_panel.screens.filament_error import FilamentErrorScreen
from crazycapy_sv08max_panel.screens.finish import FinishScreen
from crazycapy_sv08max_panel.screens.language import LanguageScreen
from crazycapy_sv08max_panel.screens.main import MainScreen
from crazycapy_sv08max_panel.screens.operate import OperateScreen
from crazycapy_sv08max_panel.screens.pause_tip import PauseTipScreen
from crazycapy_sv08max_panel.screens.printing import PrintingScreen
from crazycapy_sv08max_panel.screens.settings import SettingsScreen
from crazycapy_sv08max_panel.screens.stop_confirm import StopConfirmScreen
from crazycapy_sv08max_panel.screens.stopping import StoppingScreen
from crazycapy_sv08max_panel.screens.widgets import TftWriter
from crazycapy_sv08max_panel.screens.wifi import WifiScreen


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

    def show_page(self, page: Page) -> None:
        self.pages.append(page)

    def return_page(self) -> None:
        self.pages.append(self.return_target)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)

    def switch_to_stock(self) -> None:
        self.switched_to_stock = True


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

    def test_main_chamber_without_heater_opens_popup(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.CHAMBER_TEMP, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.CHAMBER_TIP])

    def test_main_navigation_buttons(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        screen.handle_component(MainWidget.LED, self.ctx)
        screen.handle_component(MainWidget.WIFI, self.ctx)
        self.assertEqual(self.ctx.pages, [Page.FAN_LED, Page.WIFI_DIALOG])

    def test_main_settings_opens_system(self):
        screen = MainScreen(self.panel, PrinterState(), UiConfig())
        self.assertTrue(screen.handle_component(MainWidget.MENU_SETTINGS, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.SYSTEM])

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

    def test_system_safe_disabled_actions(self):
        state = PrinterState()
        screen = SettingsScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b't1.txt="Jump to Stock\\rscreen code"', sent)
        self.assertIn(b't3.txt="Not implemented\\r- Factory Reset"', sent)
        self.assertTrue(screen.handle_component(SystemWidget.STOCK, self.ctx))
        self.assertTrue(self.ctx.switched_to_stock)
        self.assertTrue(screen.handle_component(SystemWidget.RESET, self.ctx))
        self.assertEqual(
            state.messages.current.text, "Not implemented - Factory Reset"
        )
        self.assertEqual(self.ctx.pages, [])
        self.assertEqual(self.ctx.gcode, [])

    def test_about_versions(self):
        state = PrinterState()
        state.klipper_version = "v0.14.0-8-gf7e0207c-dirty"
        state.latest_klipper_version = "v0.14.0-8"
        state.moonraker_version = "v0.11.0-11-g73e8d79"
        state.demon_version = "v3.2.2-25-g8b686181"
        screen = AboutScreen(self.panel, state)
        screen.update()
        sent = b"".join(self.panel.sent)
        self.assertIn(b'b1.txt="TBD Update"', sent)
        self.assertIn(b't0.txt="Current Klipper:"', sent)
        self.assertIn(b't5.txt="Latest Klipper:"', sent)
        self.assertIn(b't2.txt="0.14.0-8"', sent)
        self.assertIn(f't3.txt="{__version__}"'.encode(), sent)
        self.assertIn(b't6.txt="0.14.0-8"', sent)
        self.assertIn(b't4.txt="Demon 3.2.2-25"', sent)
        self.assertIn(b"t4.aph=127", sent)
        self.assertTrue(screen.handle_component(AboutWidget.OK, self.ctx))
        self.assertTrue(screen.handle_component(AboutWidget.UPDATE, self.ctx))
        self.assertEqual(self.ctx.pages, [Page.SYSTEM])
        self.assertEqual(self.ctx.gcode, [])

    def test_short_version(self):
        self.assertEqual(short_version("v0.14.0-8-gf7e0207c-dirty"), "0.14.0-8")
        self.assertEqual(short_version("v3.2.2-25-g8b686181"), "3.2.2-25")
        self.assertEqual(short_version(""), "-")
        self.assertEqual(short_version("unknown"), "unknown")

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
