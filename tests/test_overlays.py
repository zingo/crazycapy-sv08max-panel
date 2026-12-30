import asyncio
import os
import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from crazycapy_sv08max_panel.compat.sv08max.pages import LanguageWidget, MainWidget, Page
from crazycapy_sv08max_panel.config import Config
from crazycapy_sv08max_panel.messages import ERROR, INFO, WARNING, Message
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.panel.protocol import (
    ComponentEvent,
    SliderEvent,
    TouchEvent,
)
from crazycapy_sv08max_panel.prompt import Prompt, PromptButton
from crazycapy_sv08max_panel.screens.keypad import open_temperature_keypad
from crazycapy_sv08max_panel.ui.app import RUN_GCODE_TIMEOUT, App
from crazycapy_sv08max_panel.ui.message_overlay import MessageOverlay
from crazycapy_sv08max_panel.ui.prompt_overlay import PromptOverlay


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []
        self.write_count = 0

    def send(self, data: bytes) -> bool:
        self.write_count += 1
        self.sent.append(data)
        return True

    def commands(self) -> list[str]:
        return [
            part.decode("ascii", "replace")
            for part in b"".join(self.sent).split(b"\xff\xff\xff")
            if part
        ]

    def fill_colors(self) -> set[int]:
        colors = set()
        for command in self.commands():
            if command.startswith("fill "):
                colors.add(int(command.rsplit(",", 1)[-1]))
        return colors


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
        self.assertEqual(overlay.handle_touch(40, 24), "__dismiss__")
        self.assertIn(b"fill 8,10,70,28,", b"".join(panel.sent))
        self.assertIn(b'"BACK"', b"".join(panel.sent))

    def test_short_warning_uses_canvas_modal(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("Bad", WARNING, "Klipper", revision=1))
        self.assertIn("page 1", panel.commands())
        self.assertNotIn("page 5", panel.commands())
        self.assertTrue(overlay.modal)
        self.assertFalse(overlay.inline)
        self.assertTrue(overlay.handle_touch(20, 60))

    def test_long_message_uses_fullscreen(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("x" * 201, WARNING, "Klipper", revision=1))
        self.assertIn("page 1", panel.commands())
        self.assertTrue(overlay.modal)

    def test_buttonless_prompt_uses_canvas(self):
        panel = FakePanel()
        overlay = PromptOverlay(panel)
        overlay.draw(Prompt(title="Pick", text=["Choose"], visible=True))
        sent = b"".join(panel.sent)
        self.assertIn("page 1", panel.commands())
        self.assertNotIn("page 5", panel.commands())
        self.assertIn(b'"Pick"', sent)
        self.assertIn(b'"Choose"', sent)
        self.assertEqual(overlay.handle_touch(20, 60), "__dismiss__")

    def test_inline_toast_omits_source_and_page_switch(self):
        from crazycapy_sv08max_panel.themes import load_overlay_style

        style = load_overlay_style("dark")
        self.assertIsNotNone(style)
        panel = FakePanel()
        overlay = MessageOverlay(panel, style)
        transient = Message("Heating", INFO, "Klipper", expires_at=10.0, revision=2)
        self.assertTrue(overlay.can_inline(transient))
        overlay.draw(transient, inline=True)
        sent = b"".join(panel.sent)
        self.assertTrue(overlay.inline)
        self.assertNotIn("page 1", panel.commands())
        self.assertIn(b'"Heating"', sent)
        self.assertNotIn(b"Klipper: Heating", sent)
        self.assertTrue(overlay.handle_touch(100, 240))

    def test_inline_toast_line_limit(self):
        from crazycapy_sv08max_panel.themes import load_overlay_style

        style = load_overlay_style("dark")
        self.assertIsNotNone(style)
        overlay = MessageOverlay(FakePanel(), style)
        multiline = Message("word " * 28 + "tail", INFO, "Klipper", expires_at=10.0, revision=1)
        too_long = Message("word " * 90, INFO, "Klipper", expires_at=10.0, revision=2)
        persistent = Message("Check bed", WARNING, "Klipper", revision=3)
        self.assertTrue(overlay.can_inline(multiline))
        self.assertFalse(overlay.can_inline(too_long))
        self.assertFalse(overlay.can_inline(persistent))

    def test_modal_severity_styles_use_distinct_theme_colors(self):
        from crazycapy_sv08max_panel.themes import load_overlay_style
        from crazycapy_sv08max_panel.ui.overlay_style import overlay_severity_style

        style = load_overlay_style("dark")
        self.assertIsNotNone(style)
        seen = set()
        for severity in (INFO, WARNING, ERROR):
            panel = FakePanel()
            overlay = MessageOverlay(panel, style)
            overlay.draw(Message("Body", severity, "Klipper", revision=1))
            modal = overlay_severity_style(style, severity)
            colors = panel.fill_colors()
            self.assertIn(modal.border, colors)
            self.assertIn(modal.panel, colors)
            self.assertIn(modal.body, colors)
            self.assertIn(modal.accent, colors)
            seen.add((modal.border, modal.panel, modal.body))
        self.assertEqual(len(seen), 3)

    def test_theme_can_override_severity_modal_style(self):
        from dataclasses import replace

        from crazycapy_sv08max_panel.ui.overlay_style import (
            STOCK_OVERLAY_STYLE,
            OverlaySeverityStyle,
            overlay_severity_style,
        )

        custom = replace(
            STOCK_OVERLAY_STYLE,
            error_modal=OverlaySeverityStyle(accent=1, panel=2, border=3, body=4, border_width=3),
        )
        self.assertEqual(overlay_severity_style(custom, ERROR).border, 3)
        panel = FakePanel()
        overlay = MessageOverlay(panel, custom)
        overlay.draw(Message("Bad", ERROR, "Klipper", revision=1))
        self.assertTrue({1, 2, 3, 4}.issubset(panel.fill_colors()))

    def test_prompt_overlay_uses_theme_style(self):
        from crazycapy_sv08max_panel.themes import load_overlay_style

        style = load_overlay_style("dark")
        self.assertIsNotNone(style)
        panel = FakePanel()
        PromptOverlay(panel, style).draw(
            Prompt(
                title="Pick",
                text=["Choose"],
                buttons=[PromptButton("OK", "OK_CMD")],
                visible=True,
            )
        )
        colors = panel.fill_colors()
        self.assertIn(style.bg, colors)
        self.assertIn(style.panel, colors)
        self.assertIn(style.button, colors)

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
            {"CRAZYCAPY_SV08MAX_PANEL_THEME_FILE": str(Path(directory.name) / "theme.cfg")},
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
        app.settings.panel = fake
        app.show_page(Page.MAIN)
        sent = b"".join(fake.sent)
        self.assertIn(b"page 1", sent)
        self.assertNotIn(b"page 10", sent)
        self.assertIn(b'"Thermal"', sent)
        self.assertIn(b'"test-host"', sent)
        self.assertIn(b"vis t0,0", sent)
        fake.sent.clear()
        app.show_page(Page.SYSTEM)
        sent = b"".join(fake.sent)
        self.assertNotIn(b"page 1", sent)
        self.assertIn(b'"SETTINGS"', sent)
        fake.sent.clear()
        app.show_page(Page.STARTING)
        sent = b"".join(fake.sent)
        self.assertIn(b"page 1", sent)
        self.assertIn(b"vis t0,1", sent)
        fake.sent.clear()
        app.show_page(Page.MAIN)
        sent = b"".join(fake.sent)
        self.assertNotIn(b"page 1", sent)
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
            with self.assertLogs("crazycapy_sv08max_panel.ui.app", level="INFO") as logs:
                app.show_page(Page.MAIN)
            self.assertTrue(
                any('page -> 10 "stock" (unknown theme' in line for line in logs.output)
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

    async def test_language_and_ignored_errors_load_save_and_hot_reload(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            path.write_text(
                '[ui]\ntheme = "dark"\nlanguage = "de"\nignored_errors = ["Known"]\n',
                encoding="utf-8",
            )
            config.ui.theme_file = str(path)
            state = PrinterState()
            app = App(config, state)
            self.assertEqual(config.ui.language, "de")
            self.assertFalse(state.messages.error("Known failure", "Test"))
            self.assertIsNone(state.messages.current)
            app.set_language("fr")
            self.assertEqual(config.ui.language, "fr")
            app.set_ignored_errors(["Other"])
            self.assertFalse(state.messages.error("Other bad", "Test"))
            text = path.read_text(encoding="utf-8")
            self.assertIn(
                '# UI language code, for example "en".\nlanguage = "fr"',
                text,
            )
            self.assertIn(
                "# Error messages containing any of these strings are ignored.\n"
                'ignored_errors = ["Other"]',
                text,
            )
            path.write_text(
                '[ui]\ntheme = "dark"\nlanguage = "it"\nignored_errors = []\n',
                encoding="utf-8",
            )
            future = os.stat(path).st_mtime + 5
            os.utime(path, (future, future))
            app._sync_theme()
            self.assertEqual(config.ui.language, "it")
            self.assertTrue(state.messages.error("Other bad", "Test"))
            self.assertEqual(state.messages.current.text, "Other bad")

    async def test_component_release_dispatches_to_stock_screen(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "stock"
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            app = App(config, state)
            app.panel = FakePanel()
            app.show_page(Page.MAIN)
            app._handle_event(ComponentEvent(Page.MAIN.value, MainWidget.CHAMBER_TEMP, True))
            self.assertEqual(app._current_page, Page.MAIN)
            app._handle_event(ComponentEvent(Page.MAIN.value, MainWidget.CHAMBER_TEMP, False))
            self.assertEqual(app._current_page, Page.CHAMBER_TIP)

    async def test_startup_splash_then_shows_main_without_waiting(self):
        class SplashPanel(FakePanel):
            def __init__(self):
                super().__init__()
                self.splash_active = False
                self.updates = 0

            def show_startup_screen(self):
                self.splash_active = True
                return True

            def update_splash(self):
                self.updates += 1

            def send(self, data):
                self.splash_active = False
                return super().send(data)

        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            state.klippy_state = "ready"
            state.print_state = "standby"
            state.klipper_version = "v0.14.0-18-gf80637c2"
            state.demon_version = "v3.2.2-29-gb96a85a8"
            state.has_demon = True
            app = App(config, state)
            panel = SplashPanel()
            app.panel = panel
            app.main.panel = panel

            async def one_refresh():
                calls = 0

                async def stop_after(_seconds):
                    nonlocal calls
                    calls += 1
                    if calls >= 2:
                        raise asyncio.CancelledError

                with patch(
                    "crazycapy_sv08max_panel.ui.app.asyncio.sleep",
                    side_effect=stop_after,
                ):
                    with self.assertRaises(asyncio.CancelledError):
                        await app._refresh_loop()

            app.show_page(Page.STARTING)
            self.assertEqual(app._current_page, Page.STARTING)
            self.assertTrue(panel.splash_active)
            await one_refresh()
            self.assertEqual(app._current_page, Page.MAIN)
            self.assertGreaterEqual(panel.updates, 1)
            self.assertFalse(panel.splash_active)

    async def test_startup_shows_main_despite_inline_info_toast(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            state.klippy_state = "ready"
            state.print_state = "standby"
            state.messages.info("DEMONWARE Online", "Display", timeout=6.0)
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.message_overlay.panel = fake
            self.assertIsNone(app._current_page)

            async def one_refresh():
                calls = 0

                async def stop_after(_seconds):
                    nonlocal calls
                    calls += 1
                    if calls >= 2:
                        raise asyncio.CancelledError

                with patch(
                    "crazycapy_sv08max_panel.ui.app.asyncio.sleep",
                    side_effect=stop_after,
                ):
                    with self.assertRaises(asyncio.CancelledError):
                        await app._refresh_loop()

            await one_refresh()
            self.assertEqual(app._current_page, Page.MAIN)
            self.assertTrue(app.message_overlay.active)
            self.assertTrue(app.message_overlay.inline)
            self.assertIn(b"DEMONWARE Online", b"".join(fake.sent))

    async def test_refresh_auto_switches_main_and_printing(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            state.klippy_state = "ready"
            state.print_state = "standby"
            app = App(config, state)
            app.panel = FakePanel()
            app.show_page(Page.MAIN)

            async def one_refresh():
                calls = 0

                async def stop_after(_seconds):
                    nonlocal calls
                    calls += 1
                    if calls >= 2:
                        raise asyncio.CancelledError

                with patch(
                    "crazycapy_sv08max_panel.ui.app.asyncio.sleep",
                    side_effect=stop_after,
                ):
                    with self.assertRaises(asyncio.CancelledError):
                        await app._refresh_loop()

            state.print_state = "printing"
            await one_refresh()
            self.assertEqual(app._current_page, Page.PRINTING)
            state.print_state = "standby"
            await one_refresh()
            self.assertEqual(app._current_page, Page.MAIN)

    async def test_back_stack_from_main_and_printing_roots(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            app = App(config, state)
            app.panel = FakePanel()
            roots = (
                (
                    Page.MAIN,
                    (
                        Page.WIFI_DIALOG,
                        Page.FAN_LED,
                        Page.CHAMBER_TIP,
                        Page.TEMP_SETUP,
                        Page.TEMP_KEYPAD,
                    ),
                ),
                (
                    Page.PRINTING,
                    (
                        Page.WIFI_DIALOG,
                        Page.FAN_LED,
                        Page.CHAMBER_TIP,
                        Page.TEMP_SETUP,
                        Page.TEMP_KEYPAD,
                        Page.OPERATE,
                        Page.PAUSE_TIP,
                        Page.PRINT_FILAMENT,
                    ),
                ),
            )
            state.print_state = "printing"
            for root, pages in roots:
                app.show_page(Page.MOVE)
                app.show_page(root)
                self.assertEqual(app._current_page, root)
                for page in pages:
                    app.show_page(page)
                    self.assertEqual(app._current_page, page)
                    app.return_page()
                    self.assertEqual(app._current_page, root, (root, page))
                    self.assertEqual(app._page_stack, [], (root, page))

    async def test_idle_screen_update_does_not_redraw_inline_toast(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "industrial"
            config.ui.theme_file = str(Path(directory) / "theme.cfg")
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.message_overlay.panel = fake
            app.show_page(Page.CALIBRATION)
            state.messages.info("Heating", "Klipper", timeout=5.0)
            app._sync_overlays()
            fake.sent.clear()
            fake.write_count = 0
            app._update_screen(app.calibration)
            self.assertEqual(fake.sent, [])

    async def test_inline_toast_expiry_keeps_calibration_completed(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "industrial"
            config.ui.theme_file = str(Path(directory) / "theme.cfg")
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.message_overlay.panel = fake
            app.show_page(Page.CALIBRATION)
            app.calibration.mark_success("gantry")
            now = time.monotonic()
            state.messages.info(
                "Gantry leveling complete", "Klipper", timeout=2.0, now=now
            )
            app._sync_overlays()
            self.assertTrue(app.message_overlay.active)
            state.messages.tick(now + 3.0)
            app._sync_overlays()
            self.assertEqual(app._current_page, Page.CALIBRATION)
            self.assertIn("gantry", app.calibration.completed)

    async def test_run_gcode_uses_extended_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "theme.cfg")
            app = App(config, PrinterState())
            calls = []

            async def fake_gcode(script, timeout=10.0):
                calls.append((script, timeout))
                return True

            app.moonraker.gcode = fake_gcode
            app.run_gcode("G28")
            await asyncio.sleep(0)
            self.assertEqual(calls, [("G28", RUN_GCODE_TIMEOUT)])

    async def test_stock_language_screen_is_available(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "stock"
            config.ui.theme_file = str(Path(directory) / "theme.cfg")
            app = App(config, PrinterState())
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.show_page(Page.LANGUAGE)
            screen = app._screens.get(Page.LANGUAGE)
            self.assertIsNotNone(screen)
            assert screen is not None
            self.assertTrue(screen.handle_component(LanguageWidget.BACK, app))
            self.assertEqual(app._current_page, Page.SYSTEM)

    async def test_calibration_progress_returns_to_previous_page(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            state.klippy_state = "ready"
            state.has_quad_gantry_level = True
            app = App(config, state)
            app.panel = FakePanel()
            sent_scripts = []

            async def fake_gcode(script, timeout=None):
                sent_scripts.append(script)
                return True

            app.moonraker.gcode = fake_gcode
            app.show_page(Page.MOVE)
            app.start_calibration("gantry")
            task = app._calibration_task
            self.assertIsNotNone(task)
            assert task is not None
            await task
            self.assertEqual(sent_scripts, ["G28\nQUAD_GANTRY_LEVEL"])
            self.assertEqual(app._current_page, Page.MOVE)
            self.assertEqual(app._page_stack, [])
            self.assertIn("gantry", app.calibration.completed)

            app.show_page(Page.CALIBRATION)
            app.start_calibration("gantry")
            task = app._calibration_task
            assert task is not None
            await task
            self.assertEqual(app._current_page, Page.CALIBRATION)
            self.assertEqual(app._page_stack, [])

    async def test_back_stack_nested_and_clear_on_root_navigation(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            state.print_state = "printing"
            app = App(config, state)
            app.panel = FakePanel()
            app.show_page(Page.PRINTING)
            app.show_page(Page.OPERATE)
            app.show_page(Page.IF_STOP)
            app.return_page()
            self.assertEqual(app._current_page, Page.OPERATE)
            app.return_page()
            self.assertEqual(app._current_page, Page.PRINTING)
            app.show_page(Page.IF_STOP)
            app.show_page(Page.STOPPING)
            app.return_page()
            self.assertEqual(app._current_page, Page.PRINTING)
            app.show_page(Page.TEMP_SETUP)
            app.show_page(Page.MOVE)
            self.assertEqual(app._page_stack, [])

    async def test_chamber_display_saves_backup_and_reloads(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            path = Path(directory) / "crazycapy-sv08max-panel.cfg"
            config.ui.theme_file = str(path)
            state = PrinterState()
            app = App(config, state)
            self.assertEqual(state.chamber_selection, "auto")
            app.set_chamber_display(
                [
                    "temperature_sensor Chamber_Top",
                    "temperature_sensor Chamber_Base",
                ]
            )
            self.assertEqual(
                state.chamber_selection,
                [
                    "temperature_sensor Chamber_Top",
                    "temperature_sensor Chamber_Base",
                ],
            )
            text = path.read_text(encoding="utf-8")
            self.assertIn(
                'chamber_display = ["temperature_sensor Chamber_Top", '
                '"temperature_sensor Chamber_Base"]',
                text,
            )
            backup = path.parent / f"{path.name}.bak"
            self.assertEqual(backup.read_text(encoding="utf-8"), text)
            reloaded = PrinterState()
            App(config, reloaded)
            self.assertEqual(reloaded.chamber_selection, state.chamber_selection)
            app.set_chamber_display("heater")
            self.assertEqual(state.chamber_selection, "heater")
            self.assertIn('chamber_display = "heater"', path.read_text(encoding="utf-8"))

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
            with self.assertLogs("crazycapy_sv08max_panel.ui.app", level="INFO") as logs:
                app.show_page(Page.MAIN)
            self.assertTrue(any('panel: page -> 10 "dark"' in line for line in logs.output))
            app.set_theme("stock")
            fake.sent.clear()
            app.show_page(Page.SYSTEM)
            with self.assertLogs("crazycapy_sv08max_panel.ui.app", level="INFO") as logs:
                app.show_page(Page.MAIN)
            self.assertTrue(any('panel: page -> 10 "stock"' in line for line in logs.output))
            app.set_theme("dark")
            fake.sent.clear()
            with self.assertLogs("crazycapy_sv08max_panel.ui.app", level="INFO") as logs:
                app.show_page(Page.SYSTEM)
            self.assertTrue(any('panel: page -> 48 "dark"' in line for line in logs.output))

    async def test_theme_fallback_note_is_added_to_page_log(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            app = App(config, PrinterState())
            app._theme_fallbacks["MainScreen"] = '"dark/main" import failed'
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            with self.assertLogs("crazycapy_sv08max_panel.ui.app", level="INFO") as logs:
                app.show_page(Page.MAIN)
            self.assertTrue(
                any(
                    'page -> 10 "stock" ("dark/main" import failed)' in line for line in logs.output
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
            self.assertEqual(app._current_page, Page.THEME_SELECT)
            self.assertIn('theme = "stock"', path.read_text(encoding="utf-8"))
            app._handle_event(TouchEvent(40, 24, True))
            self.assertEqual(app._current_page, Page.SYSTEM)

    async def test_wifi_connect_runs_in_background_and_back_returns_to_list(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            for name, value in (
                ("wifi_enabled", True),
                ("wifi_networks", []),
                ("interface_ipv4", ""),
                ("ethernet_link", ""),
                ("wifi_ssid", ""),
                ("wifi_signal", ""),
            ):
                stack.enter_context(
                    patch(
                        "crazycapy_sv08max_panel.screens.wifi_setup." + name,
                        return_value=value,
                    )
                )
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.wifi_connecting.panel = fake
            app.wifi_list.panel = fake
            app.show_page(Page.WIFI_CONNECTING)
            with patch(
                "crazycapy_sv08max_panel.ui.app.wifi_connect",
                return_value=(True, ""),
            ):
                app.start_wifi_connect("Home", "secret")
                task = app._wifi_task
                self.assertIsNotNone(task)
                self.assertEqual(app._current_page, Page.WIFI_CONNECTING)
                app.show_page(Page.WIFI_LIST)
                self.assertEqual(app._current_page, Page.WIFI_LIST)
                await task
            self.assertEqual(app._current_page, Page.WIFI_LIST)
            self.assertTrue(app.network_ui.reload)
            self.assertIsNone(app.network_ui.selected)
            self.assertIn("Connected to Home", state.messages.current.text)
            fake.sent.clear()
            app.show_page(Page.WIFI_LIST)
            self.assertNotIn(b"page 1", b"".join(fake.sent))

    async def test_wifi_connect_completion_navigates_to_result(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            for name, value in (
                ("wifi_enabled", True),
                ("wifi_networks", []),
                ("interface_ipv4", ""),
                ("ethernet_link", ""),
                ("wifi_ssid", ""),
                ("wifi_signal", ""),
            ):
                stack.enter_context(
                    patch(
                        "crazycapy_sv08max_panel.screens.wifi_setup." + name,
                        return_value=value,
                    )
                )
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.show_page(Page.WIFI_CONNECTING)
            with patch(
                "crazycapy_sv08max_panel.ui.app.wifi_connect",
                return_value=(False, "bad password"),
            ):
                app.start_wifi_connect("Home", "wrong")
                task = app._wifi_task
                self.assertIsNotNone(task)
                await task
            self.assertEqual(app._current_page, Page.WIFI_FAILED)
            fake.sent.clear()
            app.show_page(Page.WIFI_LIST)
            self.assertEqual(app._current_page, Page.WIFI_LIST)
            self.assertNotIn(b"page 1", b"".join(fake.sent))

    async def test_wifi_connect_exception_navigates_to_failed(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "crazycapy-sv08max-panel.cfg")
            app = App(config, PrinterState())
            app.panel = FakePanel()
            app.show_page(Page.WIFI_CONNECTING)
            with patch(
                "crazycapy_sv08max_panel.ui.app.wifi_connect",
                side_effect=RuntimeError("nmcli exploded"),
            ):
                app.start_wifi_connect("Home", "secret")
                task = app._wifi_task
                self.assertIsNotNone(task)
                await task
            self.assertEqual(app._current_page, Page.WIFI_FAILED)
            self.assertTrue(app.network_ui.reload)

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
        self.assertEqual(app._theme_fallbacks["FanScreen"], '"dark/fan" init failed')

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
        open_temperature_keypad(fake, state, app, "extruder", "extruder", "Nozzle")
        self.assertEqual(app._current_page, Page.TEMP_KEYPAD)
        calls = []
        app.run_gcode = calls.append
        app._handle_event(SliderEvent(0, 0, 35, 0))
        self.assertEqual(calls, ["SET_HEATER_TEMPERATURE HEATER=extruder TARGET=35"])
        self.assertEqual(app._current_page, Page.MAIN)

    async def test_cancel_print_retries_until_print_state_changes(self):
        state = PrinterState()
        state.print_state = "printing"
        app = App(Config(), state)
        calls = []
        statuses = []

        async def gcode_response(script: str, timeout: float = 10.0) -> tuple[bool, str]:
            calls.append((script, timeout))
            statuses.append(state.stop_status)
            if len(calls) == 1:
                return False, "timeout"
            state.print_state = "cancelled"
            return True, ""

        async def no_sleep(_seconds: float) -> None:
            pass

        app.moonraker.gcode_response = gcode_response
        with patch(
            "crazycapy_sv08max_panel.ui.app.asyncio.sleep",
            side_effect=no_sleep,
        ):
            app.cancel_print()
            task = app._stop_task
            self.assertIsNotNone(task)
            await asyncio.wait_for(task, 1.0)
        self.assertEqual(
            calls,
            [("CANCEL_PRINT", 600.0), ("CANCEL_PRINT", 600.0)],
        )
        self.assertIn("Stopping", statuses[0])
        self.assertIn("retrying", statuses[1])
        self.assertEqual(state.stop_status, "")

    async def test_cancel_print_stops_waiting_when_print_state_changes(self):
        state = PrinterState()
        state.print_state = "printing"
        app = App(Config(), state)
        calls = []
        release = asyncio.Event()

        async def gcode_response(script: str, timeout: float = 10.0) -> tuple[bool, str]:
            calls.append((script, timeout))
            await release.wait()
            return True, ""

        app.moonraker.gcode_response = gcode_response
        try:
            app.cancel_print()
            task = app._stop_task
            self.assertIsNotNone(task)
            for _ in range(20):
                if calls:
                    break
                await asyncio.sleep(0.01)
            self.assertEqual(calls, [("CANCEL_PRINT", 600.0)])
            state.print_state = "cancelled"
            await asyncio.wait_for(task, 2.0)
            self.assertEqual(calls, [("CANCEL_PRINT", 600.0)])
            self.assertEqual(state.stop_status, "")
        finally:
            release.set()

    async def test_cancel_print_uses_direct_cancel_on_cold_extrude(self):
        state = PrinterState()
        state.print_state = "printing"
        app = App(Config(), state)
        calls = []
        statuses = []

        async def gcode_response(script: str, timeout: float = 10.0) -> tuple[bool, str]:
            calls.append((script, timeout))
            statuses.append(state.stop_status)
            if script == "CANCEL_PRINT":
                return False, "Extrude below minimum temp"
            state.print_state = "cancelled"
            return True, ""

        app.moonraker.gcode_response = gcode_response
        app.cancel_print()
        task = app._stop_task
        self.assertIsNotNone(task)
        await asyncio.wait_for(task, 1.0)
        self.assertEqual(
            calls,
            [
                ("CANCEL_PRINT", 600.0),
                ("CANCEL_PRINT_BASE\nTURN_OFF_HEATERS", 600.0),
            ],
        )
        self.assertIn("direct cancel", statuses[1])
        self.assertEqual(state.stop_status, "")

    async def test_cancel_print_works_without_demon_macros(self):
        state = PrinterState()
        state.print_state = "printing"
        app = App(Config(), state)
        calls = []

        async def gcode_response(script: str, timeout: float = 10.0) -> tuple[bool, str]:
            calls.append(script)
            state.print_state = "cancelled"
            return True, ""

        app.moonraker.gcode_response = gcode_response
        app.cancel_print()
        task = app._stop_task
        self.assertIsNotNone(task)
        await asyncio.wait_for(task, 1.0)
        self.assertEqual(calls, ["CANCEL_PRINT"])
        self.assertEqual(state.stop_status, "")

    async def test_leaving_stopping_page_keeps_cancel_task_running(self):
        state = PrinterState()
        state.print_state = "printing"
        app = App(Config(), state)
        fake = FakePanel()
        app.panel = fake
        app.main.panel = fake
        app.printing.panel = fake
        app.stopping.panel = fake
        app.show_page(Page.PRINTING)

        release = asyncio.Event()
        calls = []

        async def gcode_response(script: str, timeout: float = 10.0) -> tuple[bool, str]:
            calls.append(script)
            await release.wait()
            state.print_state = "cancelled"
            return True, ""

        app.moonraker.gcode_response = gcode_response
        app.cancel_print()
        task = app._stop_task
        self.assertIsNotNone(task)
        app.show_page(Page.STOPPING)
        self.assertTrue(app.stopping.handle_touch(TouchEvent(240, 236, True), app))
        self.assertEqual(app._current_page, Page.PRINTING)
        self.assertFalse(task.cancelled())
        self.assertIs(app._stop_task, task)
        self.assertNotEqual(state.stop_status, "")
        release.set()
        await asyncio.wait_for(task, 1.0)
        self.assertEqual(calls, ["CANCEL_PRINT"])
        self.assertEqual(state.stop_status, "")

    async def test_cancel_print_direct_fallback_on_missing_macro_error(self):
        state = PrinterState()
        state.print_state = "printing"
        app = App(Config(), state)
        calls = []

        async def gcode_response(script: str, timeout: float = 10.0) -> tuple[bool, str]:
            calls.append(script)
            if script == "CANCEL_PRINT":
                return False, 'Unknown command: "_DEMON_CANCEL"'
            state.print_state = "cancelled"
            return True, ""

        app.moonraker.gcode_response = gcode_response
        app.cancel_print()
        task = app._stop_task
        self.assertIsNotNone(task)
        await asyncio.wait_for(task, 1.0)
        self.assertEqual(
            calls,
            ["CANCEL_PRINT", "CANCEL_PRINT_BASE\nTURN_OFF_HEATERS"],
        )

    async def test_app_inline_toast_then_modal_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "theme.cfg")
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.message_overlay.panel = fake
            app.show_page(Page.MAIN)
            fake.sent.clear()
            state.messages.info("Heating", "Klipper", timeout=5.0)
            app._sync_overlays()
            self.assertTrue(app.message_overlay.inline)
            self.assertNotIn("page 1", fake.commands())
            self.assertIn(b'"Heating"', b"".join(fake.sent))
            state.messages.dismiss()
            app._sync_overlays()
            fake.sent.clear()
            state.messages.warning("Check bed", "Klipper")
            app._sync_overlays()
            self.assertFalse(app.message_overlay.inline)
            self.assertIn("page 1", fake.commands())

    async def test_stock_page_restored_after_modal_message_or_prompt(self):
        for use_prompt in (False, True):
            state = PrinterState()
            state.klippy_state = "ready"
            config = Config()
            config.ui.theme = "stock"
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.message_overlay.panel = fake
            app.prompt_overlay.panel = fake
            app.show_page(Page.MAIN)
            fake.sent.clear()
            if use_prompt:
                state.prompt.begin("Test")
                state.prompt.add_text("Choose")
                state.prompt.show()
            else:
                state.messages.warning("Moonraker connection lost", "Moonraker")
            app._sync_overlays()
            self.assertIn("page 1", fake.commands(), use_prompt)
            fake.sent.clear()
            if use_prompt:
                state.prompt.end()
            else:
                state.messages.dismiss()
            app._sync_overlays()
            self.assertIn("page 10", fake.commands(), use_prompt)
            self.assertEqual(app._current_page, Page.MAIN, use_prompt)

    async def test_prompt_end_restores_stock_page_with_inline_toast(self):
        state = PrinterState()
        state.klippy_state = "ready"
        config = Config()
        config.ui.theme = "stock"
        app = App(config, state)
        fake = FakePanel()
        app.panel = fake
        app.main.panel = fake
        app.message_overlay.panel = fake
        app.prompt_overlay.panel = fake
        app.show_page(Page.MAIN)
        state.prompt.begin("Test")
        state.prompt.add_text("Choose")
        state.prompt.show()
        state.messages.info("Heating", "Klipper", timeout=10.0)
        app._sync_overlays()
        self.assertTrue(app.prompt_overlay.active)
        self.assertIn("page 1", fake.commands())
        fake.sent.clear()
        state.prompt.end()
        app._sync_overlays()
        self.assertFalse(app.prompt_overlay.active)
        self.assertTrue(app.message_overlay.active)
        self.assertTrue(app.message_overlay.inline)
        self.assertIn("page 10", fake.commands())
        self.assertNotIn("page 1", fake.commands())

    async def test_layer_message_clears_modal_and_restores_stock_page(self):
        state = PrinterState()
        state.klippy_state = "ready"
        config = Config()
        config.ui.theme = "stock"
        app = App(config, state)
        fake = FakePanel()
        app.panel = fake
        app.main.panel = fake
        app.message_overlay.panel = fake
        app.prompt_overlay.panel = fake
        app.show_page(Page.MAIN)
        state.messages.info("Layer 3 of 100", "Klipper", timeout=10.0)
        state.messages.warning("Check bed", "Klipper")
        app._sync_overlays()
        self.assertFalse(app.message_overlay.inline)
        self.assertIn("page 1", fake.commands())
        fake.sent.clear()
        state.messages.dismiss()
        app._sync_overlays()
        self.assertFalse(app.message_overlay.active)
        self.assertIn("page 10", fake.commands())

    async def test_panel_reconnect_restores_page_and_overlay(self):
        state = PrinterState()
        state.klippy_state = "ready"
        config = Config()
        config.ui.theme = "stock"
        app = App(config, state)
        fake = FakePanel()
        app.panel = fake
        app.main.panel = fake
        app.message_overlay.panel = fake
        app.show_page(Page.MAIN)
        fake.sent.clear()
        fake.session = 2
        app._sync_panel_session()
        self.assertIn("page 10", fake.commands())
        state.messages.warning("Check bed", "Klipper")
        app._sync_overlays()
        self.assertIn("page 1", fake.commands())
        fake.sent.clear()
        fake.session = 3
        app._sync_panel_session()
        self.assertEqual(fake.commands(), [])
        app._sync_overlays()
        self.assertIn("page 1", fake.commands())

    async def test_overlay_clear_blocks_immediate_input(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme_file = str(Path(directory) / "theme.cfg")
            state = PrinterState()
            app = App(config, state)
            fake = FakePanel()
            app.panel = fake
            app.main.panel = fake
            app.message_overlay.panel = fake
            app.show_page(Page.MAIN)
            state.messages.info("Heating", "Klipper", now=0.0, timeout=1.0)
            app._sync_overlays()
            self.assertTrue(app.message_overlay.active)
            state.messages.tick(now=2.0)
            app._sync_overlays()
            self.assertFalse(app.message_overlay.active)
            calls = []

            class RecordingScreen:
                def handle_component(self, component, ctx):
                    calls.append(("component", component))
                    return True

                def handle_touch(self, event, ctx):
                    calls.append(("touch", event.x))
                    return True

            app._screens[app._current_page] = RecordingScreen()
            app._handle_event(ComponentEvent(Page.MAIN.value, 0, True))
            app._handle_event(TouchEvent(30, 101, True))
            self.assertEqual(calls, [])
            app._overlay_touch_guard_until = 0.0
            app._handle_event(ComponentEvent(Page.MAIN.value, 0, True))
            app._handle_event(TouchEvent(30, 101, True))
            self.assertEqual(calls, [("component", 0), ("touch", 30)])


if __name__ == "__main__":
    unittest.main()
