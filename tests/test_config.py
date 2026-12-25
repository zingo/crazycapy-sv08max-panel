import os
import pwd
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from crazycapy_sv08max_panel.config import (
    PanelConfig,
    default_theme_file,
    ensure_ui_settings_file,
    load_chamber_display,
    load_config,
    load_ignored_errors_file,
    load_language_file,
    load_theme_file,
    save_chamber_display,
    save_ignored_errors_file,
    save_language_file,
    save_theme_file,
    theme_file_mtime,
)
from crazycapy_sv08max_panel.themes import available_themes


class ConfigTests(unittest.TestCase):
    def test_theme_file_uses_sudo_caller_home(self):
        user = pwd.getpwuid(os.getuid()).pw_name
        home = Path(pwd.getpwuid(os.getuid()).pw_dir)
        with patch.dict(
            os.environ,
            {
                "HOME": "/root",
                "SUDO_USER": user,
                "CRAZYCAPY_SV08MAX_PANEL_THEME_FILE": "",
            },
        ):
            self.assertEqual(
                default_theme_file(),
                str(
                    home
                    / "printer_data"
                    / "config"
                    / "crazycapy-sv08max-panel.cfg"
                ),
            )

    def test_fast_baud_default(self):
        self.assertEqual(PanelConfig().fast_baud, 512000)

    def test_theme_file_round_trip_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            path.write_text(
                "# user comment\n[ui]\ntheme = \"stock\"\nlanguage = \"en\"\n\n"
                "[panel]\nbaud = 115200\n",
                encoding="utf-8",
            )
            self.assertEqual(load_theme_file(path), "stock")
            self.assertTrue(save_theme_file(path, "dark"))
            self.assertEqual(load_theme_file(path), "dark")
            text = path.read_text(encoding="utf-8")
            self.assertTrue(
                text.startswith(
                    "# CrazyCapy SV08 Max Panel settings\n"
                    "# The panel app also updates this file"
                )
            )
            self.assertIn("# user comment", text)
            self.assertIn('language = "en"', text)
            self.assertIn("baud = 115200", text)
            expected_comment = (
                "# Available themes: " + ", ".join(available_themes())
            )
            self.assertIn(expected_comment, text)
            self.assertEqual(text.count("# Available themes:"), 1)
            self.assertTrue(save_theme_file(path, "stock"))
            self.assertEqual(load_theme_file(path), "stock")
            text = path.read_text(encoding="utf-8")
            self.assertEqual(text.count("# Available themes:"), 1)
            self.assertEqual(
                text.count("# CrazyCapy SV08 Max Panel settings"), 1
            )
            self.assertIn(
                f'{expected_comment}\n'
                "# UI theme used by the panel (also selectable in Setup -> Theme).\n"
                'theme = "stock"',
                text,
            )
            self.assertIsNotNone(theme_file_mtime(path))
            self.assertNotIn("\n\n\n", text)

    def test_theme_file_creates_and_handles_missing_or_broken(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "crazycapy-sv08max-panel.cfg"
            self.assertIsNone(load_theme_file(path))
            self.assertTrue(save_theme_file(path, "dark"))
            self.assertEqual(load_theme_file(path), "dark")
            expected_comment = (
                "# Available themes: " + ", ".join(available_themes())
            )
            self.assertIn(
                f'[ui]\n{expected_comment}\n'
                "# UI theme used by the panel (also selectable in Setup -> Theme).\n"
                'theme = "dark"',
                path.read_text(encoding="utf-8"),
            )
            path.write_text("not toml [", encoding="utf-8")
            self.assertEqual(load_theme_file(path), "dark")
            (path.parent / f"{path.name}.bak").write_text(
                "not toml [", encoding="utf-8"
            )
            self.assertIsNone(load_theme_file(path))

    def test_chamber_display_round_trip_backup_and_sync(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            self.assertEqual(load_chamber_display(path), "auto")
            with patch("crazycapy_sv08max_panel.config.os.sync") as sync:
                self.assertTrue(save_theme_file(path, "dark"))
                self.assertTrue(save_chamber_display(path, [
                    "temperature_sensor Chamber_Top",
                    "temperature_sensor Chamber_Base",
                ]))
            self.assertGreaterEqual(sync.call_count, 4)
            self.assertEqual(load_theme_file(path), "dark")
            self.assertEqual(
                load_chamber_display(path),
                [
                    "temperature_sensor Chamber_Top",
                    "temperature_sensor Chamber_Base",
                ],
            )
            backup = path.parent / f"{path.name}.bak"
            self.assertTrue(backup.exists())
            self.assertEqual(backup.read_text(encoding="utf-8"), path.read_text(encoding="utf-8"))
            self.assertTrue(save_chamber_display(path, "heater"))
            self.assertEqual(load_chamber_display(path), "heater")
            self.assertEqual(backup.read_text(encoding="utf-8"), path.read_text(encoding="utf-8"))
            self.assertEqual(load_theme_file(path), "dark")
            self.assertTrue(save_chamber_display(path, "auto"))
            self.assertEqual(load_chamber_display(path), "auto")
            self.assertEqual(load_theme_file(path), "dark")
            path.write_text("broken [", encoding="utf-8")
            self.assertEqual(load_chamber_display(path), "auto")

    def test_language_and_ignored_errors_round_trip_with_comments(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            self.assertIsNone(load_language_file(path))
            self.assertIsNone(load_ignored_errors_file(path))
            self.assertTrue(save_language_file(path, "en"))
            self.assertEqual(load_language_file(path), "en")
            self.assertTrue(save_ignored_errors_file(path, [
                "Unknown command: LOG_Z",
                "known",
            ]))
            self.assertEqual(
                load_ignored_errors_file(path),
                ["Unknown command: LOG_Z", "known"],
            )
            self.assertTrue(save_theme_file(path, "dark"))
            self.assertTrue(save_chamber_display(path, "auto"))
            text = path.read_text(encoding="utf-8")
            self.assertEqual(text.count("# Available themes:"), 1)
            self.assertIn("# UI theme used by the panel", text)
            self.assertIn(
                '# Chamber card: "auto", "heater", or a list of up to 2 '
                "temperature sensor names.\nchamber_display = \"auto\"",
                text,
            )
            self.assertIn(
                '# UI language code, for example "en".\nlanguage = "en"',
                text,
            )
            self.assertIn(
                "# Error messages containing any of these strings are ignored.\n"
                'ignored_errors = ["Unknown command: LOG_Z", "known"]',
                text,
            )
            self.assertFalse(save_language_file(path, "  "))

    def test_ensure_ui_settings_file_adds_missing_keys_and_comments(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            self.assertTrue(ensure_ui_settings_file(
                path,
                theme="dark",
                chamber_display="auto",
                language="en",
                ignored_errors=["Known"],
            ))
            text = path.read_text(encoding="utf-8")
            for key in ("theme", "chamber_display", "language", "ignored_errors"):
                self.assertIn(f"{key} = ", text)
                self.assertIn("# ", text)
            self.assertIn("# UI theme used by the panel", text)
            self.assertIn("# Chamber card:", text)
            self.assertIn("# UI language code", text)
            self.assertIn("# Error messages containing", text)
            self.assertEqual(load_theme_file(path), "dark")
            self.assertEqual(load_chamber_display(path), "auto")
            self.assertEqual(load_language_file(path), "en")
            self.assertEqual(load_ignored_errors_file(path), ["Known"])
            path.write_text('[ui]\ntheme = "stock"\n', encoding="utf-8")
            self.assertTrue(ensure_ui_settings_file(
                path,
                theme="dark",
                chamber_display="heater",
                language="fr",
                ignored_errors=[],
            ))
            self.assertEqual(load_theme_file(path), "stock")
            self.assertEqual(load_chamber_display(path), "heater")
            self.assertEqual(load_language_file(path), "fr")
            self.assertEqual(load_ignored_errors_file(path), [])

    def test_theme_file_setting_loads_from_config(self):
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "panel.toml"
            theme_path = str(Path(directory) / "custom-panel.cfg")
            config_path.write_text(
                f'[ui]\ntheme = "dark"\ntheme_file = "{theme_path}"\n',
                encoding="utf-8",
            )
            config = load_config(str(config_path))
            self.assertEqual(config.ui.theme_file, theme_path)

    def test_legacy_fast_baud_is_migrated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "panel.toml"
            path.write_text("[panel]\nfast_baud = 921600\n", encoding="utf-8")
            self.assertEqual(load_config(str(path)).panel.fast_baud, 512000)


if __name__ == "__main__":
    unittest.main()
