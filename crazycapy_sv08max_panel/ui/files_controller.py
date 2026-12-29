"""Async file-browser actions: list, metadata, detail, delete, copy/print."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Optional

from ..compat.sv08max.pages import Page
from ..file_browser import FileBrowser
from ..moonraker.state import PrinterState

log = logging.getLogger(__name__)


class FilesController:
    def __init__(
        self,
        file_browser: FileBrowser,
        state: PrinterState,
        spawn_task: Callable[[Any], Optional[asyncio.Task]],
        current_page: Callable[[], Optional[Page]],
        current_screen: Callable[[], Any],
        files_screen: Callable[[], Any],
        update_screen: Callable[[Any], None],
        run_gcode: Callable[[str], None],
        show_page: Callable[..., None],
        note_print_start: Callable[[], None],
    ) -> None:
        self.file_browser = file_browser
        self.state = state
        self._spawn = spawn_task
        self._current_page = current_page
        self._current_screen = current_screen
        self._files_screen = files_screen
        self._update_screen = update_screen
        self._run_gcode = run_gcode
        self._show_page = show_page
        self._note_print_start = note_print_start

    def request_files(self, tab: int, page: int) -> None:
        self.file_browser.loading = True
        self.file_browser.error = ""
        self._spawn(self._load_files_page(tab, page))

    async def _load_files_page(self, tab: int, page: int) -> None:
        await self.file_browser.load_page(tab, page)
        files_screen = self._files_screen()
        if self._current_page() == Page.FILES:
            self._update_screen(self._current_screen())
            if tab == 2 and files_screen.tab == 2 and files_screen.detail is None:
                self._schedule_usb_metadata_scan()

    def _schedule_usb_metadata_scan(self) -> None:
        files_screen = self._files_screen()
        entries = [
            entry
            for entry in self.file_browser.page_entries(2, files_screen.page_index)
            if entry.needs_metadata_scan
        ]
        if entries:
            self._spawn(self._scan_usb_metadata(entries))

    async def _scan_usb_metadata(self, entries: list) -> None:
        changed = False
        for entry in entries:
            try:
                if await self.file_browser.scan_entry_metadata(entry):
                    changed = True
            except Exception as exc:
                log.debug(
                    "files: USB metadata scan failed %s: %s",
                    getattr(entry, "path", ""),
                    exc,
                )
        if changed and self._current_page() == Page.FILES:
            self.file_browser.revision += 1
            self._update_screen(self._current_screen())

    def request_file_detail(self, entry: object) -> None:
        self._spawn(self._load_file_detail(entry))

    async def _load_file_detail(self, entry: object) -> None:
        await self.file_browser.load_large_thumbnail(entry)  # type: ignore[arg-type]
        if self._current_page() == Page.FILES:
            self._update_screen(self._current_screen())

    def delete_file(self, entry: object) -> None:
        self._spawn(self._delete_file(entry))

    async def _delete_file(self, entry: object) -> None:
        path = str(getattr(entry, "path", ""))
        error = ""
        try:
            await self.file_browser.delete_entry(entry)  # type: ignore[arg-type]
        except Exception as exc:
            error = str(exc) or exc.__class__.__name__
            log.warning("files: delete failed %s: %s", path, error)
            self.state.messages.warning(f"Delete failed: {error}", "Files")
        else:
            self.state.messages.info("File deleted", "Files", timeout=4.0)
        self._files_screen().delete_finished(path, error)
        if self._current_page() == Page.FILES:
            self._update_screen(self._current_screen())

    def copy_and_print_file(self, entry: object) -> None:
        self._spawn(self._copy_and_print_file(entry))

    async def _copy_and_print_file(self, entry: object) -> None:
        path = str(getattr(entry, "path", ""))
        error = ""
        prefix = ""
        destination = ""
        try:
            if self.state.klippy_state != "ready" or self.state.print_state in (
                "printing",
                "paused",
            ):
                error = "Printer is not ready to print"
            else:
                destination = await self.file_browser.copy_entry_to_printer(
                    entry  # type: ignore[arg-type]
                )
        except Exception as exc:
            error = str(exc) or exc.__class__.__name__
            prefix = "Copy failed: "
            log.warning("files: copy failed %s: %s", path, error)
        files_screen = self._files_screen()
        if error:
            self.state.messages.warning(f"{prefix}{error}", "Files")
            files_screen.copy_finished(path, error)
            if self._current_page() == Page.FILES:
                self._update_screen(self._current_screen())
            return
        filename = destination.replace('"', "'")
        self._run_gcode(f'SDCARD_PRINT_FILE FILENAME="{filename}"')
        files_screen.copy_finished(path, "")
        self._note_print_start()
        self._show_page(Page.PRINTING)
