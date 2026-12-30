import unittest
from unittest.mock import patch

from crazycapy_sv08max_panel.compat.sv08max.pages import Page
from crazycapy_sv08max_panel.config import UiConfig
from crazycapy_sv08max_panel.moonraker.state import Heater, PrinterState
from crazycapy_sv08max_panel.panel.protocol import TouchEvent
from crazycapy_sv08max_panel.theme import (
    DEFAULT_HEAT_PALETTE,
    HeatPalette,
)
from crazycapy_sv08max_panel.themes import (
    available_themes,
    get_active_theme,
    load_active_nav,
    load_heat_palette,
    load_nav_module,
    load_overlay_style,
    load_screen_class,
    load_theme_color_map,
    load_theme_palette,
    set_active_theme,
    theme_chain,
)
from crazycapy_sv08max_panel.themes.dark.common import overlays as dark_overlays
from crazycapy_sv08max_panel.themes.dark.common import style as dark
from crazycapy_sv08max_panel.themes.dark.common.nav import nav_hotspots
from crazycapy_sv08max_panel.themes.industrial.about import (
    AboutScreen as IndustrialAboutScreen,
)
from crazycapy_sv08max_panel.themes.industrial.calibration import (
    CalibrationScreen as IndustrialCalibrationScreen,
)
from crazycapy_sv08max_panel.themes.industrial.filament import (
    FilamentToolsScreen as IndustrialFilamentToolsScreen,
)
from crazycapy_sv08max_panel.themes.industrial.language import (
    LanguageScreen as IndustrialLanguageScreen,
)
from crazycapy_sv08max_panel.themes.industrial.main import (
    MainScreen as IndustrialMainScreen,
)
from crazycapy_sv08max_panel.themes.industrial.move import (
    MoveScreen as IndustrialMoveScreen,
)
from crazycapy_sv08max_panel.themes.industrial.printing import (
    PrintingScreen as IndustrialPrintingScreen,
)
from crazycapy_sv08max_panel.themes.industrial.settings import (
    SettingsScreen as IndustrialSettingsScreen,
)
from crazycapy_sv08max_panel.themes.industrial.wifi_setup import (
    WifiListScreen as IndustrialWifiListScreen,
)
from crazycapy_sv08max_panel.ui.palette_panel import PalettePanel


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True


class FakeContext:
    def __init__(self) -> None:
        self.pages: list[object] = []
        self.gcode: list[str] = []
        self.keypad: list[object] = []
        self.languages: list[str] = []
        self.calibrations: list[str] = []

    def show_page(self, page: object) -> None:
        self.pages.append(page)

    def return_page(self) -> None:
        self.pages.append(Page.MAIN)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)

    def set_keypad_target(self, *args: object) -> None:
        self.keypad.append(args)

    def set_language(self, language: str) -> None:
        self.languages.append(language)

    def start_calibration(self, action: str) -> None:
        self.calibrations.append(action)


def _state() -> PrinterState:
    state = PrinterState()
    state.hostname = "sv08max"
    state.filename = "capybara_planter_0.2mm_PLA.gcode"
    state.print_state = "printing"
    state.klippy_state = "ready"
    state.progress = 47
    state.layer_current = 84
    state.layer_total = 176
    state.print_duration = 1800
    state.estimated_total = 5400
    state.print_speed = 90 * 60
    state.extruder = Heater(temperature=218, target=220, power=0.62)
    state.bed = Heater(temperature=60, target=60, power=0.34)
    state.chamber = Heater(temperature=34, target=40, power=0.18)
    state.fans = {"fan": 0.35}
    state.lights_on = True
    return state


class CustomThemeRegistrationTests(unittest.TestCase):
    def test_custom_themes_are_available(self) -> None:
        themes = available_themes()
        self.assertIn("industrial", themes)
        self.assertEqual(theme_chain("industrial"), ["industrial", "dark"])

    def test_inherited_pages_and_overlays_come_from_dark(self) -> None:
        fallbacks: dict[str, str] = {}
        self.assertIs(
            load_screen_class("move", "MoveScreen", "industrial", fallbacks),
            IndustrialMoveScreen,
        )
        self.assertEqual(fallbacks, {})
        style = load_overlay_style("industrial")
        self.assertIs(style, load_overlay_style("dark"))
        self.assertIsNotNone(style)

    def test_custom_main_and_printing_override_dark(self) -> None:
        self.assertIs(load_screen_class("main", "MainScreen", "industrial"), IndustrialMainScreen)
        self.assertIs(
            load_screen_class("printing", "PrintingScreen", "industrial"),
            IndustrialPrintingScreen,
        )

    def test_color_maps_recolor_dark_palette_and_overlays(self) -> None:
        color_map = load_theme_color_map("industrial")
        palette = load_theme_palette("industrial")
        self.assertEqual(color_map[dark.BG], palette["bg"])
        self.assertEqual(color_map[dark.ACCENT], palette["accent"])
        self.assertEqual(color_map[dark.TEXT], palette["text"])
        self.assertIn(dark_overlays.INFO_PANEL, color_map)
        self.assertIn(dark_overlays.WARNING_PANEL, color_map)
        self.assertIn(dark_overlays.ERROR_PANEL, color_map)
        self.assertIn(dark_overlays.WARNING_BODY, color_map)
        self.assertIn(dark_overlays.ERROR_BODY, color_map)
        self.assertEqual(len(color_map), 27)

    def test_heat_palettes_exist_per_theme(self) -> None:
        self.assertIsNone(load_heat_palette("dark"))
        self.assertIsNone(load_heat_palette("stock"))
        palette = load_heat_palette("industrial")
        self.assertIsInstance(palette, HeatPalette)
        self.assertIsNot(palette, DEFAULT_HEAT_PALETTE)


class ThemeNavigationTests(unittest.TestCase):
    def tearDown(self) -> None:
        set_active_theme("stock")

    def test_theme_navigation_resolution_and_inherited_move_touch(self) -> None:
        self.assertIsNone(load_nav_module("dark"))
        self.assertIsNone(load_nav_module("stock"))
        name = "industrial"
        module = load_nav_module(name)
        self.assertIsNotNone(module)
        assert module is not None
        self.assertTrue(module.__name__.endswith(f"{name}.common.nav"))
        set_active_theme(name)
        self.assertEqual(get_active_theme(), name)
        self.assertIs(load_active_nav(), module)
        hotspots = nav_hotspots()
        self.assertEqual(
            [action for *_rest, action in hotspots],
            ["home", "move", "files", "settings"],
        )
        base = FakePanel()
        panel = PalettePanel(base, load_theme_color_map(name))
        move_cls = load_screen_class("move", "MoveScreen", name)
        move = move_cls(panel, _state())
        move.reset()
        move.update()
        x, y, w, h, _action = next(hot for hot in hotspots if hot[-1] == "files")
        ctx = FakeContext()
        self.assertTrue(move.handle_touch(TouchEvent(x + w // 2, y + h // 2, True), ctx))
        move.handle_touch(TouchEvent(x + w // 2, y + h // 2, False), ctx)
        self.assertEqual(ctx.pages, [Page.FILES])


class ThemeTempSetupTests(unittest.TestCase):
    def test_all_themes_use_back_button_and_return(self) -> None:
        state = _state()
        for name in ("stock", "dark", "industrial"):
            base = FakePanel()
            panel = PalettePanel(base, load_theme_color_map(name))
            cls = load_screen_class("temp_setup", "TempSetupScreen", name)
            screen = cls(panel, state)
            screen.reset()
            screen.update()
            sent = b"".join(base.sent)
            self.assertIn(b'"BACK"', sent, name)
            self.assertNotIn(b'"OK"', sent, name)
            ctx = FakeContext()
            self.assertTrue(screen.handle_touch(TouchEvent(43, 24, True), ctx), name)
            self.assertEqual(ctx.pages, [Page.MAIN], name)


class IndustrialBottomNavigationTests(unittest.TestCase):
    def tearDown(self) -> None:
        set_active_theme("stock")

    def test_industrial_navigation_sits_at_bottom(self) -> None:
        set_active_theme("industrial")
        hotspots = nav_hotspots()
        self.assertEqual(len(hotspots), 4)
        for x, y, w, h, _action in hotspots:
            self.assertEqual(y, 214)
            self.assertEqual(h, 48)
            self.assertEqual(w, 108)
            self.assertLessEqual(x + w, 480)

    def test_industrial_action_pages_use_inherited_activations(self) -> None:
        set_active_theme("industrial")
        state = _state()

        def make(cls):
            base = FakePanel()
            panel = PalettePanel(base, load_theme_color_map("industrial"))
            screen = cls(panel, state)
            screen.reset()
            return screen

        screen = make(IndustrialLanguageScreen)
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(358, 60, True), ctx))
        screen.handle_touch(TouchEvent(358, 60, False), ctx)
        self.assertEqual(ctx.languages, ["zh"])

        screen = make(IndustrialAboutScreen)
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(41, 21, True), ctx))
        self.assertEqual(ctx.pages, [Page.SYSTEM])

        screen = make(IndustrialCalibrationScreen)
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(240, 58, True), ctx))
        self.assertEqual(ctx.calibrations, ["gantry"])

        screen = make(IndustrialFilamentToolsScreen)
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(41, 21, True), ctx))
        self.assertEqual(ctx.pages, [Page.MOVE])

    def test_industrial_sidebar_pages_render_and_navigate_from_bottom(self) -> None:
        set_active_theme("industrial")
        state = _state()

        def build():
            base = FakePanel()
            panel = PalettePanel(base, load_theme_color_map("industrial"))
            return base, panel

        cases = (
            (IndustrialMoveScreen, (state,), Page.FILES, "files"),
            (IndustrialSettingsScreen, (state,), Page.MOVE, "move"),
            (IndustrialLanguageScreen, (state,), Page.MAIN, "home"),
            (IndustrialAboutScreen, (state,), Page.MOVE, "move"),
            (IndustrialCalibrationScreen, (state,), Page.FILES, "files"),
            (IndustrialFilamentToolsScreen, (state,), Page.MAIN, "home"),
            (IndustrialWifiListScreen, (state, None), Page.MAIN, "home"),
        )
        for screen_cls, args, expected_page, action in cases:
            base, panel = build()
            if screen_cls is IndustrialWifiListScreen:
                from crazycapy_sv08max_panel.screens.wifi_setup import (
                    NetworkUi,
                )

                screen = screen_cls(panel, state, NetworkUi())
                screen.reset()
                screen.enabled = False
                screen._draw()
            else:
                screen = screen_cls(panel, *args)
                screen.reset()
                screen.update()
            sent = b"".join(base.sent)
            self.assertIn(b"vis t0,0", sent)
            x, y, w, h, candidate = next(hot for hot in nav_hotspots() if hot[-1] == action)
            ctx = FakeContext()
            self.assertTrue(
                screen.handle_touch(TouchEvent(x + w // 2, y + h // 2, True), ctx),
                screen_cls.__name__,
            )
            screen.handle_touch(TouchEvent(x + w // 2, y + h // 2, False), ctx)
            expected = ctx.pages[0] if ctx.pages else None
            self.assertEqual(expected, expected_page, screen_cls.__name__)


class CustomThemeSharedGraphTests(unittest.TestCase):
    def test_custom_graph_uses_incremental_dark_updates(self) -> None:

        state = _state()
        base = FakePanel()
        panel = PalettePanel(base, load_theme_color_map("industrial"))
        screen = IndustrialMainScreen(panel, state, UiConfig())
        screen.reset()
        clock = "crazycapy_sv08max_panel.themes.shared.thermal_graph.time.monotonic"
        with patch(clock, return_value=1000.0):
            screen.update()
        base.sent.clear()
        with patch(clock, return_value=1000.5):
            screen.update()
        self.assertEqual(base.sent, [])
        state.extruder = Heater(250.0, 220.0, 0.62)
        with patch(clock, return_value=1001.0):
            screen.update()
        sent = b"".join(base.sent)
        self.assertIn(b"line ", sent)
        self.assertNotIn(b"fill 9,145,302,60,", sent)

class CustomThemeChamberLabelTests(unittest.TestCase):
    def test_all_custom_theme_temp_boxes_follow_chamber_selection(self) -> None:
        state = _state()
        state.temp_sensors = {
            "temperature_sensor Chamber_Base": 29.0,
            "temperature_sensor Toolhead": 31.0,
        }
        for screen_cls, args in (
            (IndustrialMainScreen, (state, UiConfig())),
            (IndustrialPrintingScreen, (state,)),
        ):
            state.chamber_selection = ["temperature_sensor Chamber_Base"]
            base = FakePanel()
            panel = PalettePanel(base, load_theme_color_map("industrial"))
            screen = screen_cls(panel, *args)
            screen.reset()
            screen.update()
            sent = b"".join(base.sent)
            self.assertIn(b'"CHAMBER BASE"', sent, screen_cls.__name__)
            self.assertNotIn(b'"CHAMBER"', sent, screen_cls.__name__)


class CustomThemeRenderTests(unittest.TestCase):
    def test_each_theme_renders_main_and_printing_and_handles_touch(self) -> None:
        state = _state()
        ui = UiConfig()
        base = FakePanel()
        panel = PalettePanel(base, load_theme_color_map("industrial"))
        main = IndustrialMainScreen(panel, state, ui)
        main.reset()
        main.update()
        self.assertIn(b"vis t0,0", b"".join(base.sent))

        main_rect = main._hotspots()[0][0]
        main_x = main_rect[0] + main_rect[2] // 2
        main_y = main_rect[1] + main_rect[3] // 2
        ctx = FakeContext()
        self.assertTrue(main.handle_touch(TouchEvent(main_x, main_y, True), ctx))
        main.handle_touch(TouchEvent(main_x, main_y, False), ctx)
        self.assertTrue(ctx.keypad)

        base = FakePanel()
        panel = PalettePanel(base, load_theme_color_map("industrial"))
        printing = IndustrialPrintingScreen(panel, state)
        printing.reset()
        printing.update()
        self.assertIn(b"vis t0,0", b"".join(base.sent))
        rect = next(rect for rect, action in printing._hotspots() if action == "pause")
        px = rect[0] + rect[2] // 2
        py = rect[1] + rect[3] // 2
        ctx = FakeContext()
        self.assertTrue(printing.handle_touch(TouchEvent(px, py, True), ctx))
        printing.handle_touch(TouchEvent(px, py, False), ctx)
        self.assertEqual(ctx.gcode, ["PAUSE"])


if __name__ == "__main__":
    unittest.main()
