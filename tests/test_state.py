import unittest

from crazycapy_sv08max_panel.dry_run import apply_dry_gcode
from crazycapy_sv08max_panel.moonraker.state import (
    Heater,
    PrinterState,
    clamp_temperature,
)


class StateTests(unittest.TestCase):
    def test_full_status(self):
        state = PrinterState()
        state.apply_status(
            {
                "extruder": {
                    "temperature": 210.5,
                    "target": 215.0,
                    "power": 0.42,
                },
                "heater_bed": {
                    "temperature": 60.0,
                    "target": 60.0,
                    "power": 0.0,
                },
                "heater_generic chamber_temp": {
                    "temperature": 35.0,
                    "target": 40.0,
                },
                "webhooks": {"state": "ready", "state_message": "ok"},
                "print_stats": {
                    "state": "printing",
                    "filename": "part.gcode",
                },
                "display_status": {"progress": 0.25},
            }
        )
        self.assertEqual(state.extruder, Heater(210.5, 215.0, 0.42))
        self.assertEqual(state.bed, Heater(60.0, 60.0, 0.0))
        self.assertEqual(state.chamber, Heater(35.0, 40.0))
        self.assertEqual(state.klippy_state, "ready")
        self.assertEqual(state.print_state, "printing")
        self.assertEqual(state.filename, "part.gcode")
        self.assertEqual(state.progress, 25.0)

    def test_partial_update_keeps_other_values(self):
        state = PrinterState()
        state.apply_status(
            {
                "extruder": {
                    "temperature": 200.0,
                    "target": 210.0,
                    "power": 0.5,
                },
                "heater_bed": {"temperature": 50.0, "target": 55.0},
            }
        )
        state.apply_status({"extruder": {"temperature": 205.0}})
        self.assertEqual(state.extruder.temperature, 205.0)
        self.assertEqual(state.extruder.target, 210.0)
        self.assertEqual(state.extruder.power, 0.5)
        self.assertEqual(state.bed.temperature, 50.0)
        self.assertEqual(state.bed.target, 55.0)

    def test_config_ranges(self):
        state = PrinterState()
        state.apply_config_settings(
            {
                "extruder": {"min_temp": 0.0, "max_temp": 310.0},
                "heater_bed": {"min_temp": 0.0, "max_temp": 110.0},
            }
        )
        self.assertEqual(state.temp_ranges["extruder"], (0.0, 310.0))
        self.assertEqual(state.temp_ranges["bed"], (0.0, 110.0))
        self.assertEqual(state.temp_ranges["chamber"], (0.0, 100.0))

    def test_chamber_partial_keeps_target(self):
        state = PrinterState()
        state.apply_status(
            {"heater_generic chamber_temp": {"temperature": 30.0, "target": 35.0}}
        )
        state.apply_status(
            {"heater_generic chamber_temp": {"temperature": 31.0}}
        )
        self.assertIsNotNone(state.chamber)
        self.assertEqual(state.chamber.temperature, 31.0)
        self.assertEqual(state.chamber.target, 35.0)

    def test_print_timing_and_pause(self):
        state = PrinterState()
        state.apply_status(
            {
                "print_stats": {
                    "state": "printing",
                    "print_duration": 40.0,
                    "total_duration": 100.0,
                    "filament_used": 1500.0,
                },
                "gcode_move": {"speed": 120.0},
                "pause_resume": {"is_paused": True},
                "idle_timeout": {"state": "Printing"},
            }
        )
        self.assertEqual(state.print_duration, 40.0)
        self.assertEqual(state.total_duration, 100.0)
        self.assertEqual(state.filament_used, 1500.0)
        self.assertEqual(state.remaining_time, 60.0)
        self.assertEqual(state.print_speed, 120.0)
        self.assertTrue(state.is_paused)
        self.assertEqual(state.idle_state, "Printing")

    def test_fake_print_state(self):
        state = PrinterState()
        state.fake_print = True
        state.apply_status({"print_stats": {"state": "standby", "filename": ""}})
        self.assertEqual(state.print_state, "printing")
        self.assertEqual(state.filename, "FAKE_PRINT.gcode")
        self.assertEqual(state.progress, 42.0)
        self.assertGreater(state.remaining_time, 0.0)
        state.fake_paused = True
        state.apply_status({})
        self.assertEqual(state.print_state, "paused")
        self.assertTrue(state.is_paused)

    def test_dry_run_state_updates(self):
        state = PrinterState()
        self.assertTrue(
            apply_dry_gcode(
                state, "SET_GCODE_OFFSET Z_ADJUST=+0.10 MOVE=1"
            )
        )
        self.assertAlmostEqual(state.z_offset, 0.1)
        self.assertTrue(apply_dry_gcode(state, "M220 S125"))
        self.assertAlmostEqual(state.print_speed_factor, 1.25)
        self.assertTrue(apply_dry_gcode(state, "M221 S95"))
        self.assertAlmostEqual(state.flow_factor, 0.95)
        self.assertFalse(apply_dry_gcode(state, "PAUSE"))

    def test_fans_and_lights(self):
        state = PrinterState()
        state.apply_status(
            {
                "fan": {"speed": 0.5},
                "fan_generic Chamber1": {"speed": 0.25},
                "fan_generic Chamber2": {"speed": 1.0},
                "led Printer_Lights": {"color_data": [[0.0, 0.0, 0.0, 1.0]]},
            }
        )
        self.assertEqual(state.fans["fan"], 0.5)
        self.assertEqual(state.fans["fan_generic Chamber1"], 0.25)
        self.assertTrue(state.lights_on)

        state.apply_status(
            {"led Printer_Lights": {"color_data": [[0.0, 0.0, 0.0, 0.0]]}}
        )
        self.assertFalse(state.lights_on)

    def test_light_objects_and_filament_presets(self):
        state = PrinterState()
        state.light_objects = ["led Printer_Lights", "neopixel Case"]
        state.apply_status(
            {
                "led Printer_Lights": {"color_data": [[0.0, 0.0, 0.0, 0.0]]},
                "neopixel Case": {"color_data": [[0.0, 0.0, 0.0, 1.0]]},
                "gcode_macro _FILAMENT_VARIABLES": {
                    "pla_max_chamber_temp": 25,
                    "petg_max_chamber_temp": 35,
                },
            }
        )
        self.assertTrue(state.lights_on)
        self.assertEqual(state.light_targets(), ["led Printer_Lights", "neopixel Case"])
        self.assertEqual(state.chamber_presets["PLA"], 25)
        self.assertEqual(state.chamber_presets["PETG"], 35)

    def test_temperature_clamped_to_config_ranges(self):
        state = PrinterState()
        state.apply_config_settings(
            {
                "extruder": {"min_temp": 0.0, "max_temp": 310.0},
                "heater_bed": {"min_temp": 0.0, "max_temp": 110.0},
            }
        )
        self.assertEqual(clamp_temperature(300, state.temp_ranges, "bed"), 110)
        self.assertEqual(clamp_temperature(350, state.temp_ranges, "extruder"), 310)
        self.assertEqual(clamp_temperature(-5, state.temp_ranges, "extruder"), 0)

    def test_gcode_response_messages(self):
        state = PrinterState()
        state.apply_gcode_response("// action:prompt_button_group_start")
        self.assertIsNone(state.messages.current)
        state.apply_gcode_response("!! heater error")
        self.assertEqual(state.messages.current.severity, "error")
        self.assertEqual(state.messages.current.text, "heater error")

    def test_printer_name_and_hostname_fallback(self):
        state = PrinterState()
        self.assertEqual(state.display_name, "Printer")
        state.apply_printer_info({"hostname": "test-host"})
        self.assertEqual(state.display_name, "test-host")
        state.apply_printer_name("TestPrinter")
        self.assertEqual(state.printer_name, "TestPrinter")
        self.assertEqual(state.display_name, "TestPrinter")
        state.apply_printer_name("  ")
        self.assertEqual(state.printer_name, "TestPrinter")

    def test_version_info(self):
        state = PrinterState()
        state.apply_printer_info({"software_version": "v0.14.0-8-gabc"})
        state.apply_server_info({"moonraker_version": "v0.11.0-11-gdef"})
        state.apply_update_status(
            {
                "version_info": {
                    "klipper": {
                        "version": "v0.14.0-8",
                        "full_version_string": "v0.14.0-8-gabc",
                        "remote_version": "v0.14.0-8",
                    },
                    "Demon_Klipper_Essentials_Unified": {
                        "version": "v3.2.2-25",
                        "full_version_string": "v3.2.2-25-gghi",
                    },
                }
            }
        )
        self.assertEqual(state.klipper_version, "v0.14.0-8-gabc")
        self.assertEqual(state.moonraker_version, "v0.11.0-11-gdef")
        self.assertEqual(state.demon_version, "v3.2.2-25-gghi")
        self.assertEqual(state.latest_klipper_version, "v0.14.0-8")
        self.assertEqual(
            state.component_versions["Demon_Klipper_Essentials_Unified"],
            "v3.2.2-25-gghi",
        )

    def test_demon_bed_checker_warnings_are_short_info(self):
        for text in (
            "⚠️ BED_CHECKER: Probing ref_point first attempt!",
            "🚫 BED_CHECKER: Tolerance chain broken, retrying...",
            "⏳ BED_CHECKER: Extra initial wait of 5 minutes",
        ):
            state = PrinterState()
            state.apply_gcode_response(f"!! {text}")
            self.assertEqual(state.messages.current.severity, "info")
            self.assertEqual(state.messages.current.source, "Demon")
            expires = state.messages.current.expires_at
            self.assertTrue(state.messages.tick(expires + 0.1))
            self.assertIsNone(state.messages.current)

    def test_success_respond_error_is_info(self):
        state = PrinterState()
        state.apply_gcode_response("!! ✅ NEVERMORE FAN ENABLED!")
        self.assertEqual(state.messages.current.severity, "info")

    def test_ignored_klipper_console_unknown_command_is_dropped(self):
        state = PrinterState()
        state.messages.configure(["Unknown command: LOG_Z"], 0)
        state.apply_gcode_response('// Unknown command:"LOG_Z"')
        self.assertIsNone(state.messages.current)
        self.assertEqual(state.gcode_log, [])

    def test_display_message_is_shown_and_cleared(self):
        state = PrinterState()
        state.apply_status({"display_status": {"message": "Heating"}})
        self.assertEqual(state.messages.current.text, "Heating")
        self.assertEqual(state.messages.current.source, "Display")
        state.apply_status({"display_status": {"message": ""}})
        self.assertIsNone(state.messages.current)

    def test_moonraker_connection_clears_disconnect(self):
        state = PrinterState()
        state.connection_lost("socket closed")
        self.assertEqual(state.messages.current.severity, "warning")
        state.connection_restored()
        self.assertIsNone(state.messages.current)

    def test_klipper_shutdown_and_ready(self):
        state = PrinterState()
        state.apply_status(
            {"webhooks": {"state": "shutdown", "state_message": "MCU error"}}
        )
        self.assertEqual(state.messages.current.severity, "error")
        state.klippy_ready()
        self.assertIsNone(state.messages.current)

    def test_filament_sensor_errors(self):
        state = PrinterState()
        state.apply_status(
            {
                "print_stats": {"state": "printing"},
                "filament_switch_sensor added_switch": {
                    "enabled": True,
                    "filament_detected": False,
                },
            }
        )
        self.assertEqual(state.filament_error, "switch")

        state = PrinterState()
        state.apply_status(
            {
                "print_stats": {"state": "printing"},
                "filament_motion_sensor added_encoder": {
                    "enabled": True,
                    "filament_detected": False,
                },
            }
        )
        self.assertEqual(state.filament_error, "encoder")

    def test_print_layers(self):
        state = PrinterState()
        state.apply_status(
            {"print_stats": {"info": {"current_layer": 12, "total_layer": 298}}}
        )
        self.assertEqual(state.layer_current, 12)
        self.assertEqual(state.layer_total, 298)

    def test_print_error_message(self):
        state = PrinterState()
        state.apply_status(
            {"print_stats": {"state": "error", "message": "Bed lost heat"}}
        )
        self.assertEqual(state.messages.current.severity, "error")
        self.assertEqual(state.messages.current.source, "Print")

    def test_cpu_throttle_warning(self):
        state = PrinterState()
        state.apply_cpu_throttled({"flags": ["Under-Voltage Detected"]})
        self.assertEqual(state.messages.current.severity, "warning")
        state.apply_cpu_throttled({"flags": []})
        self.assertIsNone(state.messages.current)

    def test_toolhead_position_and_move_error(self):
        state = PrinterState()
        state.apply_status(
            {
                "toolhead": {"homed_axes": "xyz"},
                "gcode_move": {"position": [1.0, 2.0, 3.0]},
            }
        )
        self.assertEqual(state.homed_axes, "xyz")
        self.assertEqual(state.position, (1.0, 2.0, 3.0))
        state.apply_gcode_response("!! Move out of range: 0.0 0.0 0.0")
        self.assertIn("Move out of range", state.move_error)
        self.assertIsNone(state.messages.current)

    def test_progress_clamped(self):
        state = PrinterState()
        state.apply_status({"display_status": {"progress": 1.5}})
        self.assertEqual(state.progress, 100.0)
        state.apply_status({"display_status": {"progress": -0.5}})
        self.assertEqual(state.progress, 0.0)


if __name__ == "__main__":
    unittest.main()
