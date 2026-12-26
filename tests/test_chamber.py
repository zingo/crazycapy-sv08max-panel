import unittest

from crazycapy_sv08max_panel.chamber import (
    discover_temp_sensors,
    format_temp,
    normalize_selection,
    resolve_chamber_display,
    sensor_label,
    short_title,
)
from crazycapy_sv08max_panel.moonraker.state import Heater, PrinterState

SENSORS = [
    "temperature_host Host_CPU",
    "temperature_sensor Chamber_Base",
    "temperature_sensor Chamber_Top",
    "temperature_sensor Host_CPU",
    "temperature_sensor Toolhead",
    "temperature_sensor Toolhead_MCU",
]


class ChamberDisplayTests(unittest.TestCase):
    def test_discover_temp_sensors_filters_and_keeps_writable_sensors(self):
        self.assertEqual(
            discover_temp_sensors(
                {
                    *SENSORS,
                    "temperature_fan Exhaust",
                    "temperature_generic Ambient",
                    "heater_bed",
                    "fan",
                }
            ),
            [
                "temperature_fan Exhaust",
                "temperature_generic Ambient",
                "temperature_host Host_CPU",
                "temperature_sensor Chamber_Base",
                "temperature_sensor Chamber_Top",
                "temperature_sensor Host_CPU",
                "temperature_sensor Toolhead",
                "temperature_sensor Toolhead_MCU",
            ],
        )

    def test_sensor_labels_and_titles(self):
        self.assertEqual(sensor_label("temperature_sensor Chamber_Top"), "Chamber Top")
        self.assertEqual(
            short_title(
                [
                    "temperature_sensor Chamber_Base",
                    "temperature_sensor Chamber_Top",
                ],
                15,
            ),
            "Chamber",
        )
        self.assertEqual(
            short_title(
                [
                    "temperature_sensor Toolhead",
                    "temperature_host Host_CPU",
                ],
                10,
            ),
            "Tool+Host",
        )
        self.assertEqual(format_temp(None), "--")
        self.assertEqual(format_temp(31.6), "32")

    def test_auto_priority_heater_then_chamber_then_tool_host(self):
        self.assertEqual(
            resolve_chamber_display(True, SENSORS, "auto"),
            ("heater", []),
        )
        self.assertEqual(
            resolve_chamber_display(False, SENSORS, "auto"),
            (
                "sensors",
                [
                    "temperature_sensor Chamber_Base",
                    "temperature_sensor Chamber_Top",
                ],
            ),
        )
        self.assertEqual(
            resolve_chamber_display(
                False,
                ["temperature_host Host_CPU", "temperature_sensor Toolhead"],
                "auto",
            ),
            (
                "sensors",
                ["temperature_sensor Toolhead", "temperature_host Host_CPU"],
            ),
        )
        self.assertEqual(
            resolve_chamber_display(
                False,
                ["temperature_sensor A", "temperature_sensor B"],
                "auto",
            ),
            ("sensors", ["temperature_sensor A", "temperature_sensor B"]),
        )

    def test_auto_does_not_match_misspelled_camber(self):
        self.assertEqual(
            resolve_chamber_display(
                False,
                [
                    "temperature_sensor Camber_Base",
                    "temperature_sensor Camber_Top",
                    "temperature_sensor Toolhead",
                    "temperature_host Host_CPU",
                ],
                "auto",
            ),
            (
                "sensors",
                ["temperature_sensor Toolhead", "temperature_host Host_CPU"],
            ),
        )

    def test_manual_selection_order_limits_and_empty(self):
        self.assertEqual(normalize_selection(["a", "b", "c"]), ["a", "b"])
        self.assertEqual(normalize_selection("heater"), "heater")
        self.assertEqual(normalize_selection("unknown"), "auto")
        self.assertEqual(normalize_selection([]), [])
        self.assertEqual(
            resolve_chamber_display(
                False,
                SENSORS,
                ["temperature_sensor Toolhead", "temperature_sensor Chamber_Top"],
            ),
            (
                "sensors",
                ["temperature_sensor Toolhead", "temperature_sensor Chamber_Top"],
            ),
        )
        self.assertEqual(
            resolve_chamber_display(True, SENSORS, "heater"),
            ("heater", []),
        )
        self.assertEqual(
            resolve_chamber_display(False, SENSORS, "heater"),
            (
                "sensors",
                [
                    "temperature_sensor Chamber_Base",
                    "temperature_sensor Chamber_Top",
                ],
            ),
        )
        self.assertEqual(
            resolve_chamber_display(False, SENSORS, []),
            ("sensors", []),
        )
        self.assertEqual(
            resolve_chamber_display(False, SENSORS, ["missing"]),
            ("sensors", []),
        )
        self.assertEqual(
            resolve_chamber_display(False, SENSORS, ["missing", "temperature_sensor Toolhead"]),
            ("sensors", ["temperature_sensor Toolhead"]),
        )

    def test_state_applies_status_and_resolves_display(self):
        state = PrinterState()
        state.temp_sensor_objects = list(SENSORS)
        state.apply_status(
            {
                "temperature_sensor Toolhead": {"temperature": 42.4},
                "temperature_sensor Toolhead_MCU": {"temperature": 38.2},
                "temperature_sensor Chamber_Base": {"temperature": 29.1},
                "temperature_sensor Chamber_Top": {"temperature": 31.8},
                "temperature_host Host_CPU": {"temperature": 45.0},
            }
        )
        self.assertEqual(state.temp_sensors["temperature_sensor Chamber_Top"], 31.8)
        self.assertEqual(
            state.chamber_display_mode(),
            (
                "sensors",
                [
                    "temperature_sensor Chamber_Base",
                    "temperature_sensor Chamber_Top",
                ],
            ),
        )
        self.assertEqual(state.chamber_display_title(10), "Chamber")
        self.assertEqual(state.chamber_display_temperature(), 29.1)
        state.chamber_selection = [
            "temperature_sensor Toolhead",
            "temperature_host Host_CPU",
        ]
        self.assertEqual(state.chamber_display_title(10), "Tool+Host")
        self.assertEqual(state.chamber_display_temperature(), 42.4)
        state.chamber = Heater(35.0, 40.0, 0.2)
        state.has_chamber_heater = True
        state.chamber_selection = "auto"
        self.assertEqual(state.chamber_display_mode(), ("heater", []))
        self.assertEqual(state.chamber_display_title(10), "Chamber")
        self.assertEqual(state.chamber_display_temperature(), 35.0)


if __name__ == "__main__":
    unittest.main()
