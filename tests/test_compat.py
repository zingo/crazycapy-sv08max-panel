import unittest

from crazycapy_sv08max_panel.compat.sv08max.pages import (
    AboutWidget,
    ChamberTipWidget,
    FanWidget,
    LanguageWidget,
    MainWidget,
    Page,
    SystemWidget,
    describe_component,
)
from crazycapy_sv08max_panel.screens.fan import fan_label


class CompatTests(unittest.TestCase):
    def test_known_component_name(self):
        self.assertEqual(
            describe_component(Page.MAIN, MainWidget.NOZZLE_TEMP),
            "main/nozzle_temp",
        )
        self.assertEqual(
            describe_component(Page.CHAMBER_TIP, ChamberTipWidget.YES),
            "chamber_tip/yes",
        )
        self.assertEqual(
            describe_component(Page.FAN_LED, FanWidget.SWITCH),
            "fan_led/switch",
        )
        self.assertEqual(
            describe_component(Page.SYSTEM, SystemWidget.ABOUT),
            "system/about",
        )
        self.assertEqual(
            describe_component(Page.LANGUAGE, LanguageWidget.BACK),
            "language/back",
        )
        self.assertEqual(
            describe_component(Page.ABOUT, AboutWidget.UPDATE),
            "about/update",
        )

    def test_unknown_component_name(self):
        self.assertEqual(describe_component(99, 77), "page 99 widget 77")

    def test_fan_labels(self):
        self.assertEqual(fan_label("fan"), "Nozzle Fan")
        self.assertEqual(fan_label("fan_generic Chamber1"), "Chamber1")
        self.assertEqual(fan_label(None), "")


if __name__ == "__main__":
    unittest.main()
