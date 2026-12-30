import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from crazycapy_sv08max_panel.screens.main import MainScreen as StockMainScreen
from crazycapy_sv08max_panel.themes import (
    available_themes,
    load_overlay_style,
    load_screen_class,
    normalize_theme,
    resolve_theme,
    resolve_theme_info,
)
from crazycapy_sv08max_panel.themes.dark.chamber_tip import (
    ChamberTipScreen as DarkChamberTipScreen,
)
from crazycapy_sv08max_panel.themes.dark.fan import FanScreen as DarkFanScreen
from crazycapy_sv08max_panel.themes.dark.filament import (
    FilamentScreen as DarkFilamentScreen,
)
from crazycapy_sv08max_panel.themes.dark.filament import (
    FilamentToolsScreen as DarkFilamentToolsScreen,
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
from crazycapy_sv08max_panel.themes.dark.main import MainScreen as DarkMainScreen
from crazycapy_sv08max_panel.themes.dark.move import MoveScreen as DarkMoveScreen
from crazycapy_sv08max_panel.themes.dark.move_error import (
    MoveErrorScreen as DarkMoveErrorScreen,
)
from crazycapy_sv08max_panel.themes.dark.operate import (
    OperateScreen as DarkOperateScreen,
)
from crazycapy_sv08max_panel.themes.dark.pause_tip import (
    PauseTipScreen as DarkPauseTipScreen,
)
from crazycapy_sv08max_panel.themes.dark.printing import (
    PrintingScreen as DarkPrintingScreen,
)
from crazycapy_sv08max_panel.themes.dark.stop_confirm import (
    StopConfirmScreen as DarkStopConfirmScreen,
)
from crazycapy_sv08max_panel.themes.dark.stopping import (
    StoppingScreen as DarkStoppingScreen,
)
from crazycapy_sv08max_panel.themes.dark.temp_setup import (
    TempSetupScreen as DarkTempSetupScreen,
)
from crazycapy_sv08max_panel.themes.dark.theme_select import (
    ThemeSelectScreen as DarkThemeSelectScreen,
)
from crazycapy_sv08max_panel.themes.dark.wifi import (
    WifiScreen as DarkWifiScreen,
)


class ThemeTests(unittest.TestCase):
    def test_dark_and_stock_are_available(self):
        themes = available_themes()
        self.assertEqual(themes[0], "stock")
        self.assertIn("dark", themes)
        self.assertNotIn("error", themes)
        self.assertNotIn("setup", themes)

    def test_load_dark_override_and_stock_fallback(self):
        fallbacks = {}
        self.assertIs(
            load_screen_class("main", "MainScreen", "dark", fallbacks),
            DarkMainScreen,
        )
        self.assertIs(
            load_screen_class("printing", "PrintingScreen", "dark", fallbacks),
            DarkPrintingScreen,
        )
        self.assertIs(
            load_screen_class("operate", "OperateScreen", "dark", fallbacks),
            DarkOperateScreen,
        )
        self.assertIs(
            load_screen_class("move", "MoveScreen", "dark", fallbacks),
            DarkMoveScreen,
        )
        for module, name, cls in (
            ("fan", "FanScreen", DarkFanScreen),
            ("keypad", "KeypadScreen", DarkKeypadScreen),
            ("stop_confirm", "StopConfirmScreen", DarkStopConfirmScreen),
            ("stopping", "StoppingScreen", DarkStoppingScreen),
            ("finish", "FinishScreen", DarkFinishScreen),
            ("filament", "FilamentScreen", DarkFilamentScreen),
            ("filament", "FilamentToolsScreen", DarkFilamentToolsScreen),
            ("filament_error", "FilamentErrorScreen", DarkFilamentErrorScreen),
            ("move_error", "MoveErrorScreen", DarkMoveErrorScreen),
            ("homing", "HomingScreen", DarkHomingScreen),
            ("chamber_tip", "ChamberTipScreen", DarkChamberTipScreen),
            ("pause_tip", "PauseTipScreen", DarkPauseTipScreen),
            ("temp_setup", "TempSetupScreen", DarkTempSetupScreen),
            ("theme_select", "ThemeSelectScreen", DarkThemeSelectScreen),
            ("wifi", "WifiScreen", DarkWifiScreen),
        ):
            self.assertIs(
                load_screen_class(module, name, "dark", fallbacks), cls
            )
        self.assertEqual(fallbacks, {})
        self.assertIs(
            load_screen_class("main", "MainScreen", "stock", fallbacks),
            StockMainScreen,
        )
        self.assertIs(
            load_screen_class("main", "MainScreen", "missing", fallbacks),
            StockMainScreen,
        )
        self.assertEqual(
            fallbacks,
            {"MainScreen": 'no "missing" version'},
        )

    def test_dark_overlay_style_is_loaded(self):
        stock = load_overlay_style("stock")
        self.assertIsNone(stock)
        dark = load_overlay_style("dark")
        self.assertIsNotNone(dark)
        self.assertTrue(dark.compact_canvas)
        self.assertTrue(dark.inline_toast)
        self.assertIsNone(load_overlay_style("missing"))

    def test_available_themes_requires_page_file_and_tolerates_missing_dir(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "light").mkdir()
            (root / "light" / "main.py").write_text("", encoding="utf-8")
            (root / "empty").mkdir()
            (root / "initonly").mkdir()
            (root / "initonly" / "__init__.py").write_text(
                "", encoding="utf-8"
            )
            (root / "stale" / "__pycache__").mkdir(parents=True)
            (root / "shared").mkdir()
            (root / "shared" / "touch.py").write_text("", encoding="utf-8")
            with patch(
                "crazycapy_sv08max_panel.themes._THEMES_DIR", root
            ):
                self.assertEqual(available_themes(), ["stock", "light"])
        with patch(
            "crazycapy_sv08max_panel.themes._THEMES_DIR",
            Path("/nonexistent-themes-dir"),
        ):
            self.assertEqual(available_themes(), ["stock"])

    def test_normalize_and_resolve_theme(self):
        self.assertEqual(normalize_theme(""), "stock")
        self.assertEqual(normalize_theme("STOCK"), "stock")
        self.assertEqual(normalize_theme("dark"), "dark")
        self.assertEqual(normalize_theme("shared"), "stock")
        self.assertEqual(normalize_theme("../dark"), "stock")
        self.assertEqual(resolve_theme("dark"), "dark")
        self.assertEqual(resolve_theme("missing"), "stock")
        self.assertEqual(resolve_theme_info("dark"), ("dark", None))
        resolved, note = resolve_theme_info("missing")
        self.assertEqual(resolved, "stock")
        self.assertIn("unknown theme", note or "")
        resolved, note = resolve_theme_info("../bad")
        self.assertEqual(resolved, "stock")
        self.assertIn("invalid theme", note or "")
        resolved, note = resolve_theme_info("shared")
        self.assertEqual(resolved, "stock")
        self.assertIn("invalid theme", note or "")


if __name__ == "__main__":
    unittest.main()
