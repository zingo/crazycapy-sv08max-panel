import unittest
from types import SimpleNamespace
from unittest.mock import patch

from crazycapy_sv08max_panel.theme import (
    DEFAULT_HEAT_PALETTE,
    HeatPalette,
    heat_color,
    rgb565,
    set_heat_palette,
    target_color,
)
from crazycapy_sv08max_panel.themes import (
    load_heat_palette,
    load_theme_color_map,
    load_theme_palette,
    theme_chain,
)
from crazycapy_sv08max_panel.themes.dark.common import style as dark
from crazycapy_sv08max_panel.ui.palette_panel import PalettePanel, map_command_text


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True


class PartialThemeMetadataTests(unittest.TestCase):
    def setUp(self) -> None:
        base_heat = HeatPalette(off=rgb565(1, 2, 3), target_idle=rgb565(4, 5, 6))

        def metadata(name: str):
            if name == "dark":
                return SimpleNamespace(
                    BASE="stock",
                    PALETTE={"bg": 10, "accent": 20, "text": 40},
                    HEAT_PALETTE=base_heat,
                )
            if name == "child":
                return SimpleNamespace(
                    BASE="dark",
                    PALETTE={"accent": 30},
                    COLOR_MAP={40: 50},
                    HEAT_PALETTE={"off": 60},
                )
            return None

        self.metadata = metadata

    def test_partial_palette_and_color_map_inherit_base(self) -> None:
        with patch(
            "crazycapy_sv08max_panel.themes._load_theme_metadata",
            side_effect=self.metadata,
        ):
            self.assertEqual(theme_chain("child"), ["child", "dark"])
            palette = load_theme_palette("child")
            self.assertEqual(palette["bg"], 10)
            self.assertEqual(palette["accent"], 30)
            self.assertEqual(palette["text"], 40)
            color_map = load_theme_color_map("child")
            self.assertEqual(color_map[dark.BG], 10)
            self.assertEqual(color_map[dark.ACCENT], 30)
            self.assertEqual(color_map[dark.TEXT], 50)

    def test_partial_heat_palette_inherits_base_fields(self) -> None:
        with patch(
            "crazycapy_sv08max_panel.themes._load_theme_metadata",
            side_effect=self.metadata,
        ):
            palette = load_heat_palette("child")
            self.assertIsNotNone(palette)
            self.assertEqual(palette.off, 60)
            self.assertEqual(palette.target_idle, rgb565(4, 5, 6))
            self.assertEqual(palette.heat_stops, DEFAULT_HEAT_PALETTE.heat_stops)


class PalettePanelTests(unittest.TestCase):
    def test_commands_are_remapped_by_role(self) -> None:
        self.assertEqual(map_command_text("fill 1,2,3,4,100", {100: 200}), "fill 1,2,3,4,200")
        self.assertEqual(map_command_text("line 1,2,3,4,100", {100: 200}), "line 1,2,3,4,200")
        self.assertEqual(map_command_text("cir 10,20,5,100", {100: 200}), "cir 10,20,5,200")
        self.assertEqual(map_command_text("cirs 10,20,5,100", {100: 200}), "cirs 10,20,5,200")
        self.assertEqual(
            map_command_text('xstr 1,2,30,12,1,100,101,0,1,1,"hi"', {100: 200, 101: 201}),
            'xstr 1,2,30,12,1,200,201,0,1,1,"hi"',
        )
        self.assertEqual(map_command_text("t0.pco=100", {100: 200}), "t0.pco=200")
        self.assertEqual(map_command_text("t0.bco=100", {100: 200}), "t0.bco=200")
        self.assertEqual(map_command_text('t0.txt="100"', {100: 200}), 't0.txt="100"')

    def test_palette_panel_rewrites_packet_stream(self) -> None:
        base = FakePanel()
        panel = PalettePanel(base, {100: 200})
        panel.send(b"fill 0,0,2,2,100" + b"\xff\xff\xff" + b"t0.pco=100")
        self.assertEqual(b"".join(base.sent), b"fill 0,0,2,2,200\xff\xff\xfft0.pco=200")
        base.sent.clear()
        panel.set_color_map({})
        panel.send(b"fill 0,0,2,2,100\xff\xff\xff")
        self.assertEqual(b"".join(base.sent), b"fill 0,0,2,2,100\xff\xff\xff")


class ActiveHeatPaletteTests(unittest.TestCase):
    def tearDown(self) -> None:
        set_heat_palette(None)

    def test_theme_heat_palette_controls_helpers(self) -> None:
        palette = HeatPalette(off=rgb565(1, 2, 3), target_idle=rgb565(4, 5, 6))
        set_heat_palette(palette)
        self.assertEqual(heat_color(0.0, (0.0, 300.0)), rgb565(*palette.heat_stops[0][1]))
        self.assertEqual(target_color(30.0, 0.0), palette.off)
        self.assertEqual(target_color(35.0, 35.0), palette.target_idle)
