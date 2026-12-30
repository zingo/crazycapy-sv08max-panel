import unittest
from dataclasses import replace

from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.themes.dark.common.style import CUBE_STYLE
from crazycapy_sv08max_panel.themes.shared import coordinate_cube as cube_mod
from crazycapy_sv08max_panel.themes.shared.coordinate_cube import CoordinateCube
from crazycapy_sv08max_panel.themes.shared.print_preview import PrintPreview
from crazycapy_sv08max_panel.ui.print_controller import PrintController


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True


class CoordinateCubeMathTests(unittest.TestCase):
    def test_nice_steps_and_ticks(self) -> None:
        self.assertEqual(cube_mod._nice_step(500.0), 100.0)
        self.assertEqual(cube_mod._nice_step(60.0), 20.0)
        ticks = cube_mod._axis_ticks(0.0, 500.0, 1.0)
        self.assertEqual([value for _norm, value in ticks], [0, 100, 200, 300, 400, 500])
        self.assertEqual(ticks[0][0], 0.0)
        self.assertEqual(ticks[-1][0], 500.0)
        ticks = cube_mod._axis_ticks(220.0, 280.0, 500.0 / 60.0)
        self.assertEqual([value for _norm, value in ticks], [220, 240, 260, 280])
        self.assertAlmostEqual(ticks[-1][0], 500.0)

    def test_layout_preserves_physical_aspect(self) -> None:
        cube = CoordinateCube(
            FakePanel(),
            (0, 0, 144, 148),
            replace(CUBE_STYLE, grid_local=True, fit_floor=True, projection="orca"),
        )
        cube._layout((0.0, 200.0, 0.0, 100.0, 50.0))
        self.assertAlmostEqual(cube._unit, 2.5)
        self.assertAlmostEqual(cube._ext_x, 500.0)
        self.assertAlmostEqual(cube._ext_y, 250.0)
        self.assertAlmostEqual(cube._ext_z, 125.0)


class PrintPreviewTests(unittest.TestCase):
    def test_bounds_fall_back_to_full_bed_then_use_mesh_and_object(self) -> None:
        state = PrinterState()
        preview = PrintPreview(
            FakePanel(),
            state,
            (0, 0, 144, 148),
            replace(CUBE_STYLE, grid_local=True, fit_floor=True, projection="orca"),
        )
        self.assertFalse(preview._mesh_bounds_valid())
        self.assertEqual(preview._preview_bounds(), (0.0, 500.0, 0.0, 500.0, 500.0))
        self.assertIsNone(preview._object_bounds())

        state.print_mesh_min = (10.0, 20.0)
        state.print_mesh_max = (100.0, 150.0)
        state.print_object_height = 40.0
        self.assertTrue(preview._mesh_bounds_valid())
        self.assertEqual(preview._preview_bounds(), (10.0, 100.0, 20.0, 150.0, 40.0))
        self.assertEqual(preview._object_bounds(), (10.0, 100.0, 20.0, 150.0, 40.0))

        state.print_object_min = (15.0, 25.0)
        state.print_object_max = (90.0, 140.0)
        self.assertEqual(preview._object_bounds(), (15.0, 90.0, 25.0, 140.0, 40.0))

    def test_new_print_resets_stale_bounds_to_full_bed(self) -> None:
        state = PrinterState()
        state.print_mesh_min = (225.0, 226.0)
        state.print_mesh_max = (275.0, 262.0)
        state.filename = ""

        def spawn(coro):
            coro.close()
            return None

        controller = PrintController(
            state,
            None,
            None,
            None,
            spawn,
            lambda *args, **kwargs: None,
            lambda script: None,
        )
        controller.sync_thumbnail()
        state.filename = "new.gcode"
        controller.sync_thumbnail()
        self.assertEqual(state.print_mesh_min, (0.0, 0.0))
        self.assertEqual(state.print_mesh_max, (0.0, 0.0))
        preview = PrintPreview(
            FakePanel(),
            state,
            (0, 0, 144, 148),
            replace(CUBE_STYLE, grid_local=True, fit_floor=True, projection="orca"),
        )
        self.assertEqual(preview._preview_bounds(), (0.0, 500.0, 0.0, 500.0, 500.0))

        state.print_mesh_min = (10.0, 20.0)
        state.print_mesh_max = (100.0, 150.0)
        attach_state = PrinterState()
        attach_state.filename = "running.gcode"
        attach_state.print_mesh_min = (10.0, 20.0)
        attach_state.print_mesh_max = (100.0, 150.0)
        attach = PrintController(
            attach_state,
            None,
            None,
            None,
            spawn,
            lambda *args, **kwargs: None,
            lambda script: None,
        )
        attach.sync_thumbnail()
        self.assertEqual(attach_state.print_mesh_min, (10.0, 20.0))
        self.assertEqual(attach_state.print_mesh_max, (100.0, 150.0))

        attach_controller = attach
        attach_state.print_state = "printing"
        attach_controller.sync_thumbnail()
        attach_state.print_state = "complete"
        attach_controller.sync_thumbnail()
        self.assertEqual(attach_state.print_mesh_min, (0.0, 0.0))
        self.assertEqual(attach_state.print_mesh_max, (0.0, 0.0))

    def test_sync_only_redraws_when_preview_changes(self) -> None:
        panel = FakePanel()
        state = PrinterState()
        preview = PrintPreview(
            panel,
            state,
            (0, 0, 144, 148),
            replace(CUBE_STYLE, grid_local=True, fit_floor=True, projection="orca"),
        )
        preview.sync()
        self.assertTrue(panel.sent)
        panel.sent.clear()
        preview.sync()
        self.assertEqual(panel.sent, [])

        state.print_mesh_min = (10.0, 20.0)
        state.print_mesh_max = (100.0, 150.0)
        preview.sync()
        self.assertTrue(panel.sent)
        panel.sent.clear()
        preview.sync()
        self.assertEqual(panel.sent, [])
