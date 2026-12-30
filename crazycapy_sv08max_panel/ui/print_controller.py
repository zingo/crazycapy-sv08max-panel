"""Background print thumbnail sync and print-stop handling."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable, Optional

from ..moonraker.state import PrinterState
from ..plr import PlrController

log = logging.getLogger(__name__)
CANCEL_TIMEOUT = 600.0


class PrintController:
    def __init__(
        self,
        state: PrinterState,
        file_browser,
        moonraker,
        plr: PlrController,
        spawn_task: Callable[[Any], Optional[asyncio.Task]],
        show_page: Callable[..., None],
        run_gcode: Callable[[str], None],
    ) -> None:
        self.state = state
        self.file_browser = file_browser
        self.moonraker = moonraker
        self.plr = plr
        self._spawn = spawn_task
        self._show_page = show_page
        self._run_gcode = run_gcode
        self.thumb_for = ""
        self.thumb_task: Optional[asyncio.Task] = None
        self.start_until = 0.0
        self.stop_task: Optional[asyncio.Task] = None
        self._seen_empty = False
        self._was_printing = False

    def note_print_start(self) -> None:
        self.start_until = time.monotonic() + 60.0

    def can_leave_printing(self) -> bool:
        return time.monotonic() >= self.start_until

    def sync_thumbnail(self) -> None:
        printing = self.state.print_state in ("printing", "paused")
        if self._was_printing and not printing:
            self.state.print_mesh_min = (0.0, 0.0)
            self.state.print_mesh_max = (0.0, 0.0)
        self._was_printing = printing
        filename = self.state.filename
        if not filename:
            if self.thumb_for:
                self.thumb_for = ""
                self.state.print_thumbnail = None
            self.state.print_mesh_min = (0.0, 0.0)
            self.state.print_mesh_max = (0.0, 0.0)
            self._seen_empty = True
            return
        if filename == self.thumb_for or (
            self.thumb_task is not None and not self.thumb_task.done()
        ):
            return
        previous = self.thumb_for
        reset_bounds = bool(previous) or self._seen_empty
        self._seen_empty = False
        self._was_printing = False
        self.thumb_for = filename
        self.state.print_thumbnail = None
        self.state.print_object_height = 0.0
        self.state.print_layer_height = 0.0
        self.state.print_material = ""
        self.state.print_object_min = (0.0, 0.0)
        self.state.print_object_max = (0.0, 0.0)
        if reset_bounds:
            self.state.print_mesh_min = (0.0, 0.0)
            self.state.print_mesh_max = (0.0, 0.0)
        self.thumb_task = self._spawn(self._sync_thumbnail(filename))

    async def _sync_thumbnail(self, filename: str) -> None:
        thumbnail = None
        metadata: dict = {}
        footprint = None
        try:
            thumbnail, metadata = await self.file_browser.load_print_thumbnail(filename)
        except Exception as exc:
            log.debug("panel: print thumbnail unavailable %s: %s", filename, exc)
        try:
            footprint = await self.file_browser.load_print_footprint(filename)
        except Exception as exc:
            log.debug("panel: print footprint unavailable %s: %s", filename, exc)
        if self.state.filename == filename:
            self.state.print_thumbnail = thumbnail
            try:
                self.state.print_object_height = float(metadata.get("object_height") or 0.0)
            except (TypeError, ValueError):
                self.state.print_object_height = 0.0
            try:
                self.state.print_layer_height = float(metadata.get("layer_height") or 0.0)
            except (TypeError, ValueError):
                self.state.print_layer_height = 0.0
            self.state.print_material = str(metadata.get("filament_type") or "")
            if footprint is not None:
                self.state.print_object_min = (footprint[0], footprint[2])
                self.state.print_object_max = (footprint[1], footprint[3])
            else:
                self.state.print_object_min = (0.0, 0.0)
                self.state.print_object_max = (0.0, 0.0)
        self.thumb_task = None

    @staticmethod
    def _should_use_direct_cancel(error: str) -> bool:
        lowered = error.lower()
        if not lowered:
            return False
        return not any(marker in lowered for marker in ("not connected", "timeout", "timed out"))

    async def _gcode_cancel_request(self, script: str, timeout: float) -> tuple[bool, str]:
        task = asyncio.create_task(self.moonraker.gcode_response(script, timeout=timeout))
        try:
            while not task.done():
                if self.state.print_state not in ("printing", "paused"):
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    return True, ""
                await asyncio.wait({task}, timeout=0.5)
            return task.result()
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    async def _stop_print_loop(self) -> None:
        attempt = 0
        direct_cancel = False
        try:
            while self.state.print_state in ("printing", "paused"):
                attempt += 1
                if direct_cancel:
                    self.state.stop_status = "Stopping - using direct cancel..."
                    script = "CANCEL_PRINT_BASE\nTURN_OFF_HEATERS"
                else:
                    if attempt == 1:
                        self.state.stop_status = "Stopping, please wait..."
                    else:
                        self.state.stop_status = f"Still stopping - retrying (attempt {attempt})..."
                    script = "CANCEL_PRINT"
                ok, error = await self._gcode_cancel_request(script, CANCEL_TIMEOUT)
                if self.state.print_state not in ("printing", "paused"):
                    break
                if not direct_cancel and self._should_use_direct_cancel(error):
                    direct_cancel = True
                    continue
                if ok:
                    self.state.stop_status = "Stopping, please wait..."
                    await asyncio.sleep(1.0)
                elif error == "timeout":
                    self.state.stop_status = "Still stopping - Klipper is busy, please wait..."
                    await asyncio.sleep(3.0)
                elif direct_cancel:
                    self.state.stop_status = (
                        f"Direct stop pending - retrying (attempt {attempt + 1})..."
                    )
                    await asyncio.sleep(3.0)
                else:
                    self.state.stop_status = f"Stop failed - retrying (attempt {attempt + 1})..."
                    await asyncio.sleep(3.0)
        finally:
            if self.stop_task is asyncio.current_task():
                self.stop_task = None
                self.state.stop_status = ""

    def cancel_print(self) -> None:
        for script in self.plr.request_cancel(self.state):
            self._run_gcode(script)
        self.state.stop_status = "Stopping, please wait..."
        if self.stop_task is not None and not self.stop_task.done():
            self.stop_task.cancel()
        self.stop_task = self._spawn(self._stop_print_loop())
