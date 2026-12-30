"""Shared cached 3D print preview used by Printing pages."""

from __future__ import annotations

from typing import Optional, Tuple

from ...moonraker.state import PrinterState
from .coordinate_cube import CoordinateCube, CubeStyle

Bounds = Tuple[float, float, float, float, float]


class PrintPreview:
    def __init__(
        self,
        panel,
        state: PrinterState,
        rect: Tuple[int, int, int, int],
        style: CubeStyle,
    ) -> None:
        self.state = state
        self.cube = CoordinateCube(panel, rect, style)
        self._thumb_ref: object = None
        self._bounds_ref: object = None
        self._object_bounds_ref: object = None

    def reset(self) -> None:
        self.cube.reset()
        self._thumb_ref = None
        self._bounds_ref = None
        self._object_bounds_ref = None

    def _mesh_bounds_valid(self) -> bool:
        x0, y0 = self.state.print_mesh_min
        x1, y1 = self.state.print_mesh_max
        return x1 > x0 and y1 > y0

    def _preview_bounds(self) -> Bounds:
        state = self.state
        x0, y0 = state.print_mesh_min
        x1, y1 = state.print_mesh_max
        zmax = state.print_object_height if state.print_object_height > 0 else 500.0
        if self._mesh_bounds_valid():
            return (x0, x1, y0, y1, zmax)
        return (0.0, 500.0, 0.0, 500.0, 500.0)

    def _object_bounds(self) -> Optional[Bounds]:
        state = self.state
        ox0, oy0 = state.print_object_min
        ox1, oy1 = state.print_object_max
        height = state.print_object_height
        if ox1 > ox0 and oy1 > oy0 and height > 0:
            return (ox0, ox1, oy0, oy1, height)
        if self._mesh_bounds_valid():
            x0, y0 = state.print_mesh_min
            x1, y1 = state.print_mesh_max
            zmax = state.print_object_height if state.print_object_height > 0 else 500.0
            return (x0, x1, y0, y1, zmax)
        return None

    def _sync_static(self) -> None:
        state = self.state
        thumbnail = state.print_thumbnail
        bounds = self._preview_bounds()
        object_bounds = self._object_bounds()
        object_key = object_bounds if thumbnail is not None else None
        if (
            thumbnail is self._thumb_ref
            and bounds == self._bounds_ref
            and object_key == self._object_bounds_ref
        ):
            return
        self._thumb_ref = thumbnail
        self._bounds_ref = bounds
        self._object_bounds_ref = object_key
        self.cube.draw_static(thumbnail, bounds, object_key)

    def sync(self) -> None:
        self._sync_static()
        state = self.state
        axes = state.homed_axes.lower()
        all_homed = all(axis in axes for axis in "xyz")
        printing = state.print_state in ("printing", "paused")
        px, py, pz = state.position
        self.cube.set_position(px, py, pz, printing and all_homed)
