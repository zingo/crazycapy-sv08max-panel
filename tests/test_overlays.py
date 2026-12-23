import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from crazycapy_sv08max_panel.compat.sv08max.pages import Page
from crazycapy_sv08max_panel.config import Config
from crazycapy_sv08max_panel.messages import INFO, WARNING, Message
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.panel.protocol import ComponentEvent, SliderEvent
from crazycapy_sv08max_panel.prompt import Prompt, PromptButton
from crazycapy_sv08max_panel.screens.keypad import open_temperature_keypad
from crazycapy_sv08max_panel.ui.app import App
from crazycapy_sv08max_panel.ui.message_overlay import MessageOverlay
from crazycapy_sv08max_panel.ui.prompt_overlay import PromptOverlay


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True


class OverlayTests(unittest.TestCase):
    def test_prompt_has_close_button(self):
        panel = FakePanel()
        overlay = PromptOverlay(panel)
        overlay.draw(
            Prompt(
                title="TEST",
                text=["Choose"],
                buttons=[PromptButton("ONE", "_ONE")],
                visible=True,
            )
        )
        self.assertEqual(overlay.handle_touch(440, 20), "__dismiss__")
        self.assertTrue(panel.sent)

    def test_short_warning_uses_t0(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("Bad", WARNING, "Klipper", revision=1))
        sent = b"".join(panel.sent)
        self.assertIn(b"page 5", sent)
        self.assertIn(b't0.txt="Klipper: Bad"', sent)
        self.assertFalse(overlay.modal)
        self.assertTrue(overlay.handle_touch(20, 60))

    def test_long_message_uses_fullscreen(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("x" * 201, WARNING, "Klipper", revision=1))
        sent = b"".join(panel.sent)
        self.assertIn(b"page 1", sent)
        self.assertIn(b"fill 0,0,480,272", sent)
        self.assertTrue(overlay.modal)

    def test_buttonless_prompt_uses_t0(self):
        panel = FakePanel()
        overlay = PromptOverlay(panel)
        overlay.draw(Prompt(title="F", text=["hello"], visible=True))
        sent = b"".join(panel.sent)
        self.assertIn(b"page 5", sent)
        self.assertIn(b"t0.txt=", sent)
        self.assertEqual(overlay.handle_touch(20, 60), "__dismiss__")

    def test_info_banner_tap(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("Heating", INFO, revision=1))
        self.assertTrue(overlay.handle_touch(20, 240))


class AppOverlayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(
            os.environ,
            {
                "CRAZYCAPY_SV08MAX_PANEL_THEME_FILE": str(
                    Path(directory.name) / "theme.cfg"
                )
            },
        )
        env.start()
        self.addCleanup(env.stop)

    async def test_page5_component_dismisses_message_without_not_implemented(self):
        state = PrinterState()
        state.messages.warning("Moonraker connection lost", "Moonraker")
        app = App(Config(), state)
        app._sync_overlays()
        self.assertTrue(app.message_overlay.active)
        app._handle_event(ComponentEvent(5, 0, True))
        self.assertFalse(app.message_overlay.active)
        self.assertIsNone(state.messages.current)

    async def test_stop_sentinel_exits_event_loop(self):
        app = App(Config(), PrinterState())
        loop_task = asyncio.create_task(app._event_loop())
        app._request_stop()
        await asyncio.wait_for(loop_task, 1.0)

    async def test_main_page_uses_canvas_and_redraws_on_reentry(self):
        state = PrinterState()
        state.hostname = "test-host"
        app = App(Config(), state)
        fake = FakePanel()
        app.panel = fake
        app.main.panel = fake
        app.show_page(Page.MAIN)
        sent = b"".join(fake.sent)
        self.assertIn(b"page 1", sent)
        self.assertNotIn(b"page 10", sent)
        self.assertIn(b'"Thermal"', sent)
        self.assertIn(b'"test-host"', sent)
        self.assertIn(b"vis t0,0", sent)
        fake.sent.clear()
        app.show_page(Page.SYSTEM)
        self.assertIn(b"page 48", b"".join(fake.sent))
        fake.sent.clear()
        app.show_page(Page.STARTING)
        sent = b"".join(fake.sent)
        self.assertIn(b"page 1", sent)
        self.assertIn(b"vis t0,1", sent)
        fake.sent.clear()
        app.show_page(Page.MAIN)
        sent = b"".join(fake.sent)
        self.assertIn(b"page 1", sent)
        self.assertIn(b'"Thermal"', sent)

    async def test_stock_theme_uses_stock_main_page(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "stock"
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            self.assertEqual(app.current_theme(), "stock")
            app.show_page(Page.MAIN)
            sent = b"".join(fake.sent)
            self.assertIn(b"page 10", sent)
            self.assertNotIn(b"page 1\xff", sent)
            self.assertNotIn(b'"Thermal"', sent)

    async def test_unknown_theme_falls_back_to_stock_and_logs_inline(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "does_not_exist"
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            app = App(config, PrinterState())
            self.assertEqual(app.current_theme(), "stock")
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            with self.assertLogs(
                "crazycapy_sv08max_panel.ui.app", level="INFO"
            ) as logs:
                app.show_page(Page.MAIN)
            self.assertTrue(
                any(
                    'page -> 10 "stock" (unknown theme' in line
                    for line in logs.output
                )
            )

    async def test_theme_switch_rebuilds_screen_and_writes_file(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            config.ui.theme_file = str(path)
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.show_page(Page.MAIN)
            self.assertIn(b"page 1", b"".join(fake.sent))
            fake.sent.clear()
            app.set_theme("stock")
            sent = b"".join(fake.sent)
            self.assertIn(b"page 10", sent)
            self.assertNotIn(b'"Thermal"', sent)
            self.assertIn('theme = "stock"', path.read_text(encoding="utf-8"))
            self.assertIn("# Available themes:", path.read_text(encoding="utf-8"))
            fake.sent.clear()
            app.set_theme("dark")
            sent = b"".join(fake.sent)
            self.assertIn(b"page 1", sent)
            self.assertIn(b'"Thermal"', sent)
            self.assertIn('theme = "dark"', path.read_text(encoding="utf-8"))

    async def test_theme_loads_from_file_and_external_edit_is_applied(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            path.write_text('[ui]\ntheme = "stock"\n', encoding="utf-8")
            config.ui.theme = "dark"
            config.ui.theme_file = str(path)
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            self.assertEqual(app.current_theme(), "stock")
            app.show_page(Page.MAIN)
            self.assertIn(b"page 10", b"".join(fake.sent))
            path.write_text('[ui]\ntheme = "dark"\n', encoding="utf-8")
            future = os.stat(path).st_mtime + 5
            os.utime(path, (future, future))
            fake.sent.clear()
            app._sync_theme()
            sent = b"".join(fake.sent)
            self.assertIn(b"page 1", sent)
            self.assertIn(b'"Thermal"', sent)

    async def test_page_log_includes_active_theme(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            app = App(config, PrinterState())
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            with self.assertLogs(
                "crazycapy_sv08max_panel.ui.app", level="INFO"
            ) as logs:
                app.show_page(Page.MAIN)
            self.assertTrue(
                any('panel: page -> 10 "dark"' in line for line in logs.output)
            )
            app.set_theme("stock")
            fake.sent.clear()
            app.show_page(Page.SYSTEM)
            with self.assertLogs(
                "crazycapy_sv08max_panel.ui.app", level="INFO"
            ) as logs:
                app.show_page(Page.MAIN)
            self.assertTrue(
                any('panel: page -> 10 "stock"' in line for line in logs.output)
            )
            app.set_theme("dark")
            fake.sent.clear()
            with self.assertLogs(
                "crazycapy_sv08max_panel.ui.app", level="INFO"
            ) as logs:
                app.show_page(Page.SYSTEM)
            self.assertTrue(
                any(
                    'panel: page -> 48 "stock" (no "dark" version)'
                    in line
                    for line in logs.output
                )
            )

    async def test_theme_fallback_note_is_added_to_page_log(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            app = App(config, PrinterState())
            app._theme_fallbacks["MainScreen"] = (
                '"dark/main" import failed'
            )
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            with self.assertLogs(
                "crazycapy_sv08max_panel.ui.app", level="INFO"
            ) as logs:
                app.show_page(Page.MAIN)
            self.assertTrue(
                any(
                    'page -> 10 "stock" ("dark/main" import failed)' in line
                    for line in logs.output
                )
            )

    async def test_theme_select_page_applies_theme_and_returns_system(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            config.ui.theme_file = str(path)
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.show_page(Page.SYSTEM)
            app.show_page(Page.THEME_SELECT)
            self.assertEqual(app._current_page, Page.THEME_SELECT)
            self.assertIn(b"page 1", b"".join(fake.sent))
            from crazycapy_sv08max_panel.panel.protocol import TouchEvent

            app._handle_event(TouchEvent(100, 80, True))
            self.assertEqual(app.current_theme(), "stock")
            self.assertEqual(state.ui_theme, "stock")
            self.assertIn('theme = "stock"', path.read_text(encoding="utf-8"))
            app._handle_event(TouchEvent(40, 242, True))
            self.assertEqual(app._current_page, Page.SYSTEM)

    async def test_broken_theme_constructor_falls_back_to_stock(self):
        from crazycapy_sv08max_panel import themes as themes_pkg
        from crazycapy_sv08max_panel.screens.fan import FanScreen

        real_loader = themes_pkg.load_screen_class

        def broken_loader(module, name, theme, fallbacks=None):
            if module == "fan" and theme == "dark":
                class BrokenFanScreen:
                    def __init__(self, *args, **kwargs):
                        raise TypeError("old constructor")

                return BrokenFanScreen
            return real_loader(module, name, theme, fallbacks)

        with patch(
            "crazycapy_sv08max_panel.themes.load_screen_class",
            side_effect=broken_loader,
        ):
            config = Config()
            app = App(config, PrinterState())
        self.assertIsInstance(app.fan, FanScreen)
        self.assertEqual(
            app._theme_fallbacks["FanScreen"], '"dark/fan" init failed'
        )

    async def test_page5_component_dismisses_prompt(self):
        state = PrinterState()
        state.prompt.begin("Test")
        state.prompt.add_text("Choose")
        state.prompt.show()
        app = App(Config(), state)
        app._sync_overlays()
        self.assertTrue(app.prompt_overlay.active)
        app._handle_event(ComponentEvent(5, 0, True))
        self.assertFalse(app.prompt_overlay.active)
        self.assertFalse(state.prompt.visible)

    async def test_keypad_slider_sets_pending_heater_even_with_stale_page(self):
        state = PrinterState()
        app = App(Config(), state)
        fake = FakePanel()
        app.panel = fake
        app.main.panel = fake
        app.show_page(Page.MAIN)
        open_temperature_keypad(
            fake, state, app, "extruder", "extruder", "Nozzle"
        )
        self.assertEqual(app._current_page, Page.TEMP_KEYPAD)
        calls = []
        app.run_gcode = calls.append
        app._handle_event(SliderEvent(0, 0, 35, 0))
        self.assertEqual(
            calls, ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=35"]
        )
        self.assertEqual(app._current_page, Page.MAIN)


if __name__ == "__main__":
    unittest.main()
