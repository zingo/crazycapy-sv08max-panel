import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from crazycapy_sv08max_panel.compat.sv08max.pages import (
    FinishWidget,
    Page,
    ReprintWidget,
)
from crazycapy_sv08max_panel.config import Config
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.plr import (
    CLEAR_SCRIPT,
    PlrController,
    PlrState,
    height_problem,
    load_state,
    patch_available,
    save_state,
    strip_plr_prefix,
)
from crazycapy_sv08max_panel.screens.finish import FinishScreen
from crazycapy_sv08max_panel.screens.plr_prompt import PlrPromptScreen
from crazycapy_sv08max_panel.ui.app import App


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
        self.resumed = 0
        self.cancelled = 0

    def show_page(self, page: Page) -> None:
        self.pages.append(page)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)

    def resume_plr(self) -> None:
        self.resumed += 1

    def cancel_plr_prompt(self) -> None:
        self.cancelled += 1


class PlrFileTests(unittest.TestCase):
    def test_round_trip_compact_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plr.state"
            state = PlrState(True, 14.6, 123.456, False)
            self.assertTrue(save_state(state, path))
            self.assertEqual(
                path.read_text(encoding="utf-8"),
                '{"i":1,"z":14.6,"e":123.456,"a":0}',
            )
            self.assertEqual(load_state(path), state)

    def test_missing_and_malformed_state_default_safely(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plr.state"
            self.assertEqual(load_state(path), PlrState())
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(load_state(path), PlrState())
            path.write_text("[]", encoding="utf-8")
            self.assertEqual(load_state(path), PlrState())
            path.write_bytes(b"")
            self.assertEqual(load_state(path), PlrState())
            path.write_bytes(b"\xff\xfe\x00")
            self.assertEqual(load_state(path), PlrState())
            path.write_text(
                '{"i":1,"z":"nan","e":"inf","a":"bad"}', encoding="utf-8"
            )
            self.assertEqual(load_state(path), PlrState())
            path.write_text(" " * 5000, encoding="utf-8")
            self.assertEqual(load_state(path), PlrState())

    def test_failed_state_write_is_non_fatal(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state-dir"
            path.mkdir()
            self.assertFalse(save_state(PlrState(True, 1.0, 2.0, True), path))

    def test_strip_plr_prefix(self):
        self.assertEqual(strip_plr_prefix("plr/part.gcode"), "part.gcode")
        self.assertEqual(strip_plr_prefix("a/plr/b.gcode"), "b.gcode")
        self.assertEqual(strip_plr_prefix("part.gcode"), "part.gcode")
        self.assertEqual(strip_plr_prefix("plr/"), "")

    def test_patch_detection_requires_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gcode_move.py"
            self.assertFalse(patch_available(path))
            path.write_text("class GCodeMove: pass\n", encoding="utf-8")
            self.assertFalse(patch_available(path))
            path.write_bytes(b"")
            self.assertFalse(patch_available(path))
            path.write_bytes(b"\xff\xfe\x00")
            self.assertFalse(patch_available(path))
            path.write_text(
                'open("/home/sovol/sovol_plr_height", "w")\n',
                encoding="utf-8",
            )
            self.assertTrue(patch_available(path))

    def test_height_problem_checks_missing_zero_and_corrupt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sovol_plr_height"
            self.assertEqual(height_problem(path), "missing or unreadable")
            path.write_bytes(b"")
            self.assertEqual(height_problem(path), "missing or unreadable")
            path.write_text("{bad", encoding="utf-8")
            self.assertEqual(height_problem(path), "invalid JSON")
            path.write_text("[]", encoding="utf-8")
            self.assertEqual(height_problem(path), "invalid data")
            path.write_text('{"Z": "nan", "commandline": "G1 X1 Y1 Z1"}', encoding="utf-8")
            self.assertEqual(height_problem(path), "invalid Z")
            path.write_text('{"Z": "1.0", "commandline": ""}', encoding="utf-8")
            self.assertEqual(height_problem(path), "missing command line")
            path.write_text(
                '{"Z": "1.0", "commandline": "G1 X1 Y1 Z1.0"}',
                encoding="utf-8",
            )
            self.assertIsNone(height_problem(path))


class PlrControllerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.state_file = self.root / "plr.state"
        self.gcode_move = self.root / "gcode_move.py"
        self.gcode_move.write_text(
            'path = "/home/sovol/sovol_plr_height"\n', encoding="utf-8"
        )
        self.plr_script = self.root / "plr.sh"
        self.plr_script.write_text("#!/bin/sh\n", encoding="utf-8")
        self.clear_script = self.root / "clear_plr.sh"
        self.clear_script.write_text("#!/bin/sh\n", encoding="utf-8")
        self.height_file = self.root / "sovol_plr_height"
        self.height_file.write_text(
            '{"Z": "1.0", "commandline": "G1 X1 Y1 Z1.0"}',
            encoding="utf-8",
        )
        self.state = PrinterState()
        self.state.klippy_state = "ready"
        self.state.has_plr = True
        self.state.print_state = "standby"

    def controller(self):
        return PlrController(
            self.state_file,
            self.gcode_move,
            self.plr_script,
            self.clear_script,
            self.height_file,
        )

    def test_autodetect_requires_macros_and_patch(self):
        self.state.has_plr = False
        controller = self.controller()
        self.assertFalse(controller.pending_prompt(self.state))
        self.assertFalse(controller.enabled)
        self.assertFalse(self.state_file.exists())

        self.state.has_plr = True
        self.gcode_move.write_text("no patch here\n", encoding="utf-8")
        controller = self.controller()
        self.assertFalse(controller.pending_prompt(self.state))
        self.assertFalse(controller.enabled)
        self.assertFalse(self.state_file.exists())

    def test_autodetect_requires_nonempty_scripts(self):
        self.plr_script.unlink()
        controller = self.controller()
        self.assertFalse(controller.pending_prompt(self.state))
        self.assertFalse(controller.enabled)
        self.plr_script.write_bytes(b"")
        controller = self.controller()
        self.assertFalse(controller.pending_prompt(self.state))
        self.assertFalse(controller.enabled)
        self.plr_script.write_text("if then\n", encoding="utf-8")
        controller = self.controller()
        self.assertFalse(controller.pending_prompt(self.state))
        self.assertFalse(controller.enabled)
        self.plr_script.write_text("#!/bin/sh\n", encoding="utf-8")
        self.clear_script.unlink()
        controller = self.controller()
        self.assertFalse(controller.pending_prompt(self.state))
        self.assertFalse(controller.enabled)
        self.clear_script.write_bytes(b"")
        controller = self.controller()
        self.assertFalse(controller.pending_prompt(self.state))
        self.assertFalse(controller.enabled)
        self.clear_script.write_text("if then\n", encoding="utf-8")
        controller = self.controller()
        self.assertFalse(controller.pending_prompt(self.state))
        self.assertFalse(controller.enabled)

    def test_disabled_does_not_touch_existing_state(self):
        save_state(PlrState(True, 2.0, 3.0, True), self.state_file)
        before = self.state_file.read_text(encoding="utf-8")
        self.gcode_move.write_text("unpatched\n", encoding="utf-8")
        controller = self.controller()
        self.state.print_state = "printing"
        self.state.gcode_position = (10.0, 20.0, 5.0, 4.0)
        self.assertEqual(controller.sync(self.state), [])
        self.assertEqual(self.state_file.read_text(encoding="utf-8"), before)
        self.assertFalse(controller.enabled)

    def test_startup_prompt_and_clear(self):
        save_state(PlrState(True, 14.6, 12.345, True), self.state_file)
        controller = self.controller()
        self.assertTrue(controller.pending_prompt(self.state))
        self.assertEqual(controller.clear_prompt(), [CLEAR_SCRIPT])
        self.assertFalse(load_state(self.state_file).interrupted)
        self.assertFalse(controller.pending_prompt(self.state))

    def test_pending_prompt_only_when_idle(self):
        save_state(PlrState(True, 14.6, 12.345, True), self.state_file)
        controller = self.controller()
        for print_state in ("complete", "cancelled", "error"):
            self.state.print_state = print_state
            self.assertFalse(controller.pending_prompt(self.state))
        self.state.print_state = "standby"
        self.assertTrue(controller.pending_prompt(self.state))

    def test_print_start_saves_flag_and_file(self):
        controller = self.controller()
        self.state.print_state = "printing"
        self.state.gcode_position = (1.0, 2.0, 0.2, 1.5)
        self.state.absolute_extrude = True
        self.assertEqual(controller.sync(self.state), ["save_last_file"])
        saved = load_state(self.state_file)
        self.assertEqual(saved, PlrState(True, 0.2, 1.5, True))

        with patch("crazycapy_sv08max_panel.plr.save_state") as save:
            self.assertEqual(controller.sync(self.state), [])
            save.assert_not_called()

    def test_only_z_change_persists_during_printing(self):
        controller = self.controller()
        self.state.print_state = "printing"
        self.state.gcode_position = (1.0, 2.0, 0.2, 1.5)
        controller.sync(self.state)

        with patch(
            "crazycapy_sv08max_panel.plr.save_state", wraps=save_state
        ) as save:
            self.state.gcode_position = (5.0, 6.0, 0.2, 9.9)
            self.assertEqual(controller.sync(self.state), [])
            save.assert_not_called()

            self.state.gcode_position = (5.0, 6.0, 0.4, 10.0)
            self.state.absolute_extrude = False
            self.assertEqual(controller.sync(self.state), [])
            save.assert_called_once()

        self.assertEqual(load_state(self.state_file), PlrState(True, 0.4, 10.0, False))
        self.assertGreater(self.state_file.stat().st_size, 0)
        self.assertLess(self.state_file.stat().st_size, 64)

    def test_completion_clears_once(self):
        controller = self.controller()
        self.state.print_state = "printing"
        self.state.gcode_position = (1.0, 2.0, 0.2, 1.5)
        controller.sync(self.state)
        self.state.print_state = "complete"
        self.assertEqual(controller.sync(self.state), [CLEAR_SCRIPT])
        self.assertFalse(load_state(self.state_file).interrupted)
        self.assertEqual(controller.sync(self.state), [])

    def test_cancel_request_clears_and_does_not_restart_tracking(self):
        controller = self.controller()
        self.state.print_state = "printing"
        self.state.gcode_position = (1.0, 2.0, 0.2, 1.5)
        controller.sync(self.state)
        self.assertEqual(controller.request_cancel(self.state), [CLEAR_SCRIPT])
        self.assertFalse(load_state(self.state_file).interrupted)
        self.state.print_state = "cancelled"
        self.assertEqual(controller.sync(self.state), [])

    def test_state_parses_gcode_position_and_extrusion_mode(self):
        state = PrinterState()
        state.apply_status(
            {
                "gcode_move": {
                    "gcode_position": [1.5, 2.5, 3.25, 4.75],
                    "absolute_extrude": False,
                }
            }
        )
        self.assertEqual(state.gcode_position, (1.5, 2.5, 3.25, 4.75))
        self.assertFalse(state.absolute_extrude)

    def test_resume_refuses_missing_or_corrupt_height_file(self):
        controller = self.controller()
        controller.enabled = True
        self.height_file.unlink()
        self.assertEqual(controller.resume_error(), "missing or unreadable")
        self.height_file.write_bytes(b"")
        self.assertEqual(controller.resume_error(), "missing or unreadable")
        self.height_file.write_text("{broken", encoding="utf-8")
        self.assertEqual(controller.resume_error(), "invalid JSON")
        self.height_file.write_text("[]", encoding="utf-8")
        self.assertEqual(controller.resume_error(), "invalid data")

    def test_resume_refuses_scripts_missing_after_detection(self):
        save_state(PlrState(True, 14.6, 12.345, True), self.state_file)
        controller = self.controller()
        self.assertTrue(controller.pending_prompt(self.state))
        self.plr_script.unlink()
        self.assertEqual(controller.resume_error(), "PLR scripts unavailable")
        self.plr_script.write_text("#!/bin/sh\n", encoding="utf-8")
        self.clear_script.write_text("if then\n", encoding="utf-8")
        self.assertEqual(controller.resume_error(), "PLR scripts unavailable")

    def test_resume_script_uses_saved_e_and_extrusion_mode(self):
        controller = self.controller()
        controller.enabled = True
        controller.params = PlrState(True, 5.0, 12.345, True)
        self.assertEqual(
            controller.resume_script(),
            "G92 E12.345\nRESUME_INTERRUPTED Z_HEIGHT=5.000",
        )
        controller.params.absolute_extrude = False
        self.assertEqual(
            controller.resume_script(),
            "G92 E12.345\nM83\nRESUME_INTERRUPTED Z_HEIGHT=5.000",
        )


class PlrScreenTests(unittest.TestCase):
    def test_stock_prompt_dispatches_yes_and_no(self):
        screen = PlrPromptScreen()
        ctx = FakeContext()
        self.assertTrue(screen.handle_component(ReprintWidget.YES, ctx))
        self.assertTrue(screen.handle_component(ReprintWidget.NO, ctx))
        self.assertEqual(ctx.resumed, 1)
        self.assertEqual(ctx.cancelled, 1)

    def test_dark_prompt_dispatches_actions(self):
        from crazycapy_sv08max_panel.themes.dark.plr_prompt import (
            PlrPromptScreen as DarkPlrPromptScreen,
        )

        screen = DarkPlrPromptScreen(FakePanel())
        screen.update()
        ctx = FakeContext()
        self.assertTrue(screen.handle_component(ReprintWidget.YES, ctx))
        self.assertTrue(screen.handle_component(ReprintWidget.NO, ctx))
        self.assertEqual(ctx.resumed, 1)
        self.assertEqual(ctx.cancelled, 1)

    def test_finish_reprint_strips_plr_prefix(self):
        state = PrinterState()
        state.filename = "plr/part.gcode"
        ctx = FakeContext()
        screen = FinishScreen(FakePanel(), state)
        self.assertTrue(screen.handle_component(FinishWidget.REPRINT, ctx))
        self.assertEqual(
            ctx.gcode,
            ['SDCARD_PRINT_FILE FILENAME="part.gcode"'],
        )
        self.assertEqual(ctx.pages, [Page.PRINTING])


class PlrAppTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.state_file = self.root / "plr.state"
        self.gcode_move = self.root / "gcode_move.py"
        self.gcode_move.write_text(
            'path = "/home/sovol/sovol_plr_height"\n', encoding="utf-8"
        )
        self.plr_script = self.root / "plr.sh"
        self.plr_script.write_text("#!/bin/sh\n", encoding="utf-8")
        self.clear_script = self.root / "clear_plr.sh"
        self.clear_script.write_text("#!/bin/sh\n", encoding="utf-8")
        self.height_file = self.root / "sovol_plr_height"
        self.height_file.write_text(
            '{"Z": "1.0", "commandline": "G1 X1 Y1 Z1.0"}',
            encoding="utf-8",
        )
        env = patch.dict(
            os.environ,
            {
                "CRAZYCAPY_SV08MAX_PANEL_THEME_FILE": str(
                    self.root / "crazycapy-sv08max-panel.cfg"
                ),
                "CRAZYCAPY_SV08MAX_PANEL_PLR_STATE": str(self.state_file),
                "CRAZYCAPY_SV08MAX_PANEL_GCODE_MOVE": str(self.gcode_move),
                "CRAZYCAPY_SV08MAX_PANEL_PLR_SCRIPT": str(self.plr_script),
                "CRAZYCAPY_SV08MAX_PANEL_CLEAR_PLR_SCRIPT": str(
                    self.clear_script
                ),
                "CRAZYCAPY_SV08MAX_PANEL_PLR_HEIGHT": str(self.height_file),
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def make_app(self):
        config = Config()
        config.ui.theme = "stock"
        config.ui.theme_file = str(self.root / "crazycapy-sv08max-panel.cfg")
        state = PrinterState()
        state.klippy_state = "ready"
        state.has_plr = True
        state.print_state = "standby"
        app = App(config, state)
        fake = FakePanel()
        app.panel = fake
        app.main.panel = fake
        app.plr_prompt.panel = fake
        return app, state, fake

    async def one_refresh(self, app):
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

    async def test_startup_shows_plr_prompt_instead_of_main(self):
        save_state(PlrState(True, 14.6, 12.345, True), self.state_file)
        app, state, _fake = self.make_app()
        self.assertIsNone(app._current_page)
        await self.one_refresh(app)
        self.assertEqual(app._current_page, Page.IF_REPRINT)

    async def test_startup_without_pending_plr_shows_main(self):
        app, _state, _fake = self.make_app()
        await self.one_refresh(app)
        self.assertEqual(app._current_page, Page.MAIN)
        self.assertFalse(self.state_file.exists())

    async def test_corrupt_state_still_starts_main(self):
        self.state_file.write_bytes(b"\x00\xff{broken")
        app, _state, _fake = self.make_app()
        await self.one_refresh(app)
        self.assertEqual(app._current_page, Page.MAIN)

    async def test_corrupt_height_refuses_resume_without_crash(self):
        save_state(PlrState(True, 14.6, 12.345, True), self.state_file)
        self.height_file.write_text("{broken", encoding="utf-8")
        app, _state, _fake = self.make_app()
        scripts: list[str] = []
        app.run_gcode = scripts.append  # type: ignore[method-assign]
        await self.one_refresh(app)
        self.assertEqual(app._current_page, Page.IF_REPRINT)
        app.resume_plr()
        self.assertEqual(scripts, [])
        self.assertEqual(app._current_page, Page.IF_REPRINT)
        self.assertIsNotNone(app.state.messages.current)
        self.assertIn("PLR resume data", app.state.messages.current.text)

    async def test_prompt_resume_cancel_and_finish_cleaning(self):
        save_state(PlrState(True, 14.6, 12.345, False), self.state_file)
        app, state, _fake = self.make_app()
        scripts: list[str] = []
        app.run_gcode = scripts.append  # type: ignore[method-assign]
        await self.one_refresh(app)
        self.assertEqual(app._current_page, Page.IF_REPRINT)
        app.resume_plr()
        self.assertIn(
            "G92 E12.345\nM83\nRESUME_INTERRUPTED Z_HEIGHT=14.600",
            scripts,
        )
        self.assertEqual(app._current_page, Page.PRINTING)

        # The resume page stays until printing actually starts.
        await self.one_refresh(app)
        self.assertEqual(app._current_page, Page.PRINTING)
        state.print_state = "printing"
        state.gcode_position = (10.0, 20.0, 0.2, 12.5)
        await self.one_refresh(app)
        self.assertIn("save_last_file", scripts)
        self.assertTrue(load_state(self.state_file).interrupted)
        state.print_state = "complete"
        await self.one_refresh(app)
        self.assertIn(CLEAR_SCRIPT, scripts)
        self.assertFalse(load_state(self.state_file).interrupted)

    async def test_cancel_prompt_clears_state_and_cleans_up(self):
        save_state(PlrState(True, 14.6, 12.345, True), self.state_file)
        app, state, _fake = self.make_app()
        scripts: list[str] = []
        app.run_gcode = scripts.append  # type: ignore[method-assign]
        app.cancel_plr_prompt()
        self.assertEqual(scripts, [CLEAR_SCRIPT])
        self.assertFalse(load_state(self.state_file).interrupted)
        self.assertEqual(app._current_page, Page.MAIN)

    async def test_cancel_print_requests_plr_cleanup(self):
        save_state(PlrState(True, 14.6, 12.345, True), self.state_file)
        app, state, _fake = self.make_app()
        state.print_state = "printing"
        scripts: list[str] = []
        app.run_gcode = scripts.append  # type: ignore[method-assign]
        app.plr.sync(state)
        scripts.clear()
        state.print_state = "cancelled"
        app.cancel_print()
        self.assertIn(CLEAR_SCRIPT, scripts)
        self.assertFalse(load_state(self.state_file).interrupted)
        if app._stop_task is not None:
            await asyncio.wait_for(app._stop_task, 1.0)


if __name__ == "__main__":
    unittest.main()
