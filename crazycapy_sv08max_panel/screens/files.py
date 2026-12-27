"""Canvas G-code file selector with 64x64 thumbnails and recent reprints."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..compat.sv08max.pages import Page
from ..file_browser import (
    FileBrowser,
    FileEntry,
    Thumbnail,
    detail_name,
    disk_usage_text,
    display_name,
    duration_text,
    is_usb_path,
    primary_info,
    secondary_info,
    size_text,
    thumbnail_rects,
)
from ..moonraker.state import PrinterState
from ..panel.protocol import TouchEvent, raw, visibility
from ..panel.serial import Panel
from ..plr import strip_plr_prefix
from ..theme import rgb565
from ..ui.draw import BACK_RECT, draw_back_button, fill, text_font, wrap_lines
from .base import BaseScreen, ScreenContext

SCREEN_W = 480
SCREEN_H = 272
HEADER_Y = 10
HEADER_H = 28
FILES_RECT = (82, HEADER_Y, 66, HEADER_H)
USB_RECT = (152, HEADER_Y, 58, HEADER_H)
RECENT_RECT = (214, HEADER_Y, 84, HEADER_H)
PAGE_TEXT_RECT = (304, 18, 72, 12)
PREV_RECT = (380, HEADER_Y, 40, HEADER_H)
NEXT_RECT = (424, HEADER_Y, 40, HEADER_H)
DIVIDER_Y = 42
ROW_X = (8, 244)
ROW_Y0 = 47
ROW_STEP = 68
ROW_W = 228
ROW_H = 66
THUMB_SIZE = 64
LARGE_THUMB_SIZE = 160
LARGE_THUMB_RECT = (20, 50, LARGE_THUMB_SIZE, LARGE_THUMB_SIZE)
DELETE_RECT = (16, 216, 148, 40)
COPY_RECT = DELETE_RECT
PRINT_RECT = (316, 216, 148, 40)
HINT_RECT = (168, 228, 144, 14)
CONFIRM_CANCEL_RECT = (24, 216, 208, 40)
CONFIRM_DELETE_RECT = (248, 216, 208, 40)
FOOTER_Y = 256


@dataclass(frozen=True)
class FilesPalette:
    bg: int
    panel: int
    card: int
    border: int
    accent: int
    text: int
    muted: int
    button: int
    button_active: int
    danger_bg: int
    danger_border: int


STOCK_PALETTE = FilesPalette(
    bg=rgb565(57, 60, 65),
    panel=rgb565(49, 48, 49),
    card=rgb565(49, 48, 49),
    border=rgb565(123, 121, 131),
    accent=rgb565(0, 246, 255),
    text=rgb565(255, 255, 255),
    muted=rgb565(179, 189, 204),
    button=rgb565(98, 101, 106),
    button_active=rgb565(49, 48, 49),
    danger_bg=rgb565(145, 38, 44),
    danger_border=rgb565(255, 90, 90),
)


def _contains(
    rect: Tuple[int, int, int, int], x: int, y: int
) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


class FilesScreen(BaseScreen):
    page = Page.FILES
    palette = STOCK_PALETTE

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        browser: FileBrowser,
        display_page: int = 1,
    ) -> None:
        self.panel = panel
        self.state = state
        self.browser = browser
        self.display_page = display_page
        self.tab = 0
        self.page_index = 0
        self.detail: Optional[FileEntry] = None
        self.confirm_delete = False
        self._deleting = ""
        self._copying = ""
        self._confirm_key: Optional[object] = None
        self._list_base_key: Optional[object] = None
        self._list_thumbs_drawn: set[Tuple[object, ...]] = set()
        self._detail_base_key: Optional[object] = None
        self._detail_thumb_key: Optional[object] = None
        self._rows: List[Tuple[Tuple[int, int, int, int], FileEntry]] = []
        self._rect_cache: dict[
            Tuple[object, ...],
            List[Tuple[int, int, int, int, int]],
        ] = {}

    def reset(self) -> None:
        if self.tab == 2:
            self.browser.loaded_usb = False
        self.detail = None
        self.confirm_delete = False
        self._deleting = ""
        self._copying = ""
        self._confirm_key = None
        self._list_base_key = None
        self._list_thumbs_drawn = set()
        self._detail_base_key = None
        self._detail_thumb_key = None
        self._rows = []

    def _palette_button(
        self,
        rect: Tuple[int, int, int, int],
        label: str,
        active: bool = False,
        font: int = 1,
        height: int = 12,
        danger: bool = False,
    ) -> None:
        p = self.palette
        x, y, w, h = rect
        if danger:
            bg = p.danger_bg
            border = p.danger_border
            color = p.text
        else:
            bg = p.button_active if active else p.button
            border = p.accent if active else p.border
            color = p.accent if active else p.text
        fill(self.panel, x, y, w, h, bg)
        self._outline(x, y, w, h, border)
        text_font(
            self.panel,
            x + 2,
            y + (h - height) // 2,
            w - 4,
            height,
            label,
            color,
            bg,
            font,
            1,
        )

    def _outline(self, x: int, y: int, w: int, h: int, color: int) -> None:
        fill(self.panel, x, y, w, 1, color)
        fill(self.panel, x, y + h - 1, w, 1, color)
        fill(self.panel, x, y, 1, h, color)
        fill(self.panel, x + w - 1, y, 1, h, color)

    def _draw_header(self, page_count: int) -> None:
        p = self.palette
        draw_back_button(
            self.panel,
            BACK_RECT,
            button=p.button,
            border=p.border,
            color=p.text,
        )
        self._palette_button(FILES_RECT, "FILES", active=self.tab == 0)
        self._palette_button(USB_RECT, "USB", active=self.tab == 2)
        self._palette_button(RECENT_RECT, "RECENT", active=self.tab == 1)
        text_font(
            self.panel,
            *PAGE_TEXT_RECT,
            f"PAGE {self.page_index + 1}/{page_count}",
            p.muted,
            p.bg,
            1,
            1,
        )
        self._palette_button(PREV_RECT, "<")
        self._palette_button(NEXT_RECT, ">")
        fill(self.panel, 8, DIVIDER_Y, 464, 2, p.accent)

    def _draw_footer(self) -> None:
        p = self.palette
        if self.browser.loading:
            hint = "LOADING..."
        elif self.tab == 0:
            hint = "TAP ITEM FOR DETAILS"
        elif self.tab == 2:
            hint = "TAP USB FILE FOR DETAILS"
        else:
            hint = "TAP RECENT FOR DETAILS"
        text_font(self.panel, 8, FOOTER_Y, 228, 12, hint, p.muted, p.bg, 1, 0)
        if self.tab == 2:
            free = self.browser.usb_disk_free
            total = self.browser.usb_disk_total
        else:
            free = self.browser.disk_free
            total = self.browser.disk_total
        text_font(
            self.panel,
            240,
            FOOTER_Y,
            232,
            12,
            disk_usage_text(free, total),
            p.accent,
            p.bg,
            1,
            2,
        )

    def _placeholder(self, x: int, y: int, size: int = THUMB_SIZE) -> None:
        p = self.palette
        self._outline(x, y, size, size, p.border)
        for offset in (14, 24, 34, 44):
            scaled = offset * size // THUMB_SIZE
            width = (38 if offset < 44 else 24) * size // THUMB_SIZE
            fill(self.panel, x + size * 12 // 64, y + scaled, width, max(2, size // 32), p.muted)
        fill(
            self.panel,
            x + size * 36 // 64,
            y + size * 10 // 64,
            size * 16 // 64,
            size * 14 // 64,
            p.button_active,
        )
        self._outline(
            x + size * 36 // 64,
            y + size * 10 // 64,
            size * 16 // 64,
            size * 14 // 64,
            p.border,
        )

    def _send_thumb(
        self,
        entry: FileEntry,
        thumb: Thumbnail,
        x: int,
        y: int,
        size: int,
        cache_tag: object = "small",
    ) -> None:
        key = (entry.path, cache_tag, self.palette.card, x, y, size)
        rects = self._rect_cache.get(key)
        if rects is None:
            rects = thumbnail_rects(
                thumb, self.palette.card, size, size
            )
            self._rect_cache[key] = rects
        data = b"".join(
            raw(f"fill {x + rx},{y + ry},{rw},{rh},{color}")
            for rx, ry, rw, rh, color in rects
        )
        if data:
            self.panel.send(data)

    def _thumbnail(self, entry: FileEntry, x: int, y: int) -> None:
        if entry.thumbnail is not None:
            self._send_thumb(entry, entry.thumbnail, x, y, THUMB_SIZE)
            return
        self._placeholder(x, y)

    def _draw_list_base(self) -> None:
        p = self.palette
        page_count = self.browser.page_count(self.tab)
        self.page_index = max(0, min(self.page_index, page_count - 1))
        self._rows = []
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, p.bg)
        self._draw_header(page_count)
        entries = self.browser.page_entries(self.tab, self.page_index)
        if self.browser.loading and not entries:
            text_font(
                self.panel, 20, 124, 440, 24, "Loading files...",
                p.muted, p.bg, 2, 1,
            )
        elif self.browser.error:
            text_font(
                self.panel, 20, 112, 440, 24, "File list unavailable",
                p.accent, p.bg, 2, 1,
            )
            text_font(
                self.panel, 20, 140, 440, 16, self.browser.error[:72],
                p.muted, p.bg, 1, 1,
            )
        elif not entries:
            if self.tab == 0:
                message = "No G-code files found"
            elif self.tab == 2:
                message = (
                    "No USB G-code files"
                    if self.browser.usb_mounted
                    else "No USB disk found"
                )
            else:
                message = "No recent prints"
            text_font(
                self.panel, 20, 124, 440, 24, message,
                p.muted, p.bg, 2, 1,
            )
        else:
            for slot, entry in enumerate(entries):
                col = slot % 2
                row = slot // 2
                x = ROW_X[col]
                y = ROW_Y0 + row * ROW_STEP
                fill(self.panel, x, y, ROW_W, ROW_H, p.card)
                self._outline(x, y, ROW_W, ROW_H, p.border)
                tx = x + 71
                tw = ROW_W - 77
                text_font(
                    self.panel, tx, y + 2, tw, 18, display_name(entry),
                    p.text, p.card, 2, 0,
                )
                text_font(
                    self.panel, tx, y + 21, tw, 14, primary_info(entry),
                    p.accent, p.card, 1, 0,
                )
                text_font(
                    self.panel, tx, y + 38, tw, 14, secondary_info(entry),
                    p.muted, p.card, 1, 0,
                )
                self._rows.append(((x, y, ROW_W, ROW_H), entry))
        self._draw_footer()

    def _draw_list_thumbs(self) -> None:
        p = self.palette
        for rect, entry in self._rows:
            x = rect[0] + 1
            y = rect[1] + 1
            token: Tuple[object, ...] = (
                entry.path,
                p.card,
                id(entry.thumbnail) if entry.thumbnail is not None else None,
            )
            if token in self._list_thumbs_drawn:
                continue
            self._list_thumbs_drawn.add(token)
            fill(self.panel, x, y, THUMB_SIZE, THUMB_SIZE, p.card)
            if entry.thumbnail is not None:
                self._send_thumb(entry, entry.thumbnail, x, y, THUMB_SIZE)
            else:
                self._placeholder(x, y, THUMB_SIZE)

    def _update_list(self) -> None:
        key = (
            self.tab,
            self.page_index,
            self.browser.revision,
            self.browser.loading,
            self.browser.error,
        )
        if key != self._list_base_key:
            self._list_base_key = key
            self._list_thumbs_drawn.clear()
            self._draw_list_base()
        self._draw_list_thumbs()

    def _detail_rows(self, entry: FileEntry) -> List[Tuple[str, str]]:
        rows = [
            ("Time", duration_text(entry.estimated_time)),
            (
                "Layers",
                f"{entry.layer_count or '?'} @ "
                f"{entry.layer_height if entry.layer_height is not None else '?'}mm",
            ),
            ("Material", entry.filament_type or "?"),
            ("Size", size_text(entry.size)),
            ("Slicer", entry.slicer or "?"),
        ]
        if entry.modified > 0:
            rows.append(
                (
                    "Modified",
                    time.strftime(
                        "%Y-%m-%d %H:%M", time.localtime(entry.modified)
                    ),
                )
            )
        if entry.status:
            rows.append(("Status", entry.status))
        return rows

    @staticmethod
    def _detail_layout_key(entry: FileEntry) -> Tuple[object, ...]:
        return (
            entry.path,
            entry.estimated_time,
            entry.layer_count,
            entry.layer_height,
            entry.filament_type,
            entry.slicer,
            entry.size,
            entry.modified,
            entry.status,
        )

    def _draw_detail_base(self, entry: FileEntry) -> None:
        p = self.palette
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, p.bg)
        draw_back_button(
            self.panel,
            BACK_RECT,
            button=p.button,
            border=p.border,
            color=p.text,
        )
        text_font(
            self.panel, 110, 16, 260, 18, "FILE DETAILS",
            p.accent, p.bg, 2, 1,
        )
        fill(self.panel, 8, DIVIDER_Y, 464, 2, p.accent)
        fill(self.panel, 16, 46, 168, 168, p.card)
        self._outline(16, 46, 168, 168, p.border)
        name = detail_name(entry)
        wrapped = wrap_lines(name, 34)
        name_lines = wrapped[:2]
        if len(wrapped) > 2:
            name_lines[1] = name_lines[1][:31] + "..."
        for index, line in enumerate(name_lines):
            text_font(
                self.panel, 196, 46 + index * 18, 272, 18, line,
                p.text, p.bg, 2, 0,
            )
        y = 88
        for label, value in self._detail_rows(entry)[:7]:
            text_font(
                self.panel, 196, y, 82, 14, label, p.muted, p.bg, 1, 0
            )
            text_font(
                self.panel, 282, y, 186, 14, value, p.text, p.bg, 1, 0
            )
            y += 17
        if is_usb_path(entry.path):
            self._palette_button(
                COPY_RECT, "COPY + PRINT", active=True, font=2, height=18
            )
            self._palette_button(
                PRINT_RECT, "PRINT", font=2, height=18
            )
        else:
            self._palette_button(
                DELETE_RECT, "DELETE", danger=True, font=2, height=18
            )
            self._palette_button(
                PRINT_RECT, "PRINT", active=True, font=2, height=18
            )
        self._draw_detail_hint(entry)

    def _draw_detail_hint(self, entry: FileEntry) -> None:
        p = self.palette
        if self._copying == entry.path:
            hint = "COPYING..."
        elif self._deleting == entry.path:
            hint = "DELETING..."
        elif self.state.klippy_state != "ready" or self.state.print_state in (
            "printing",
            "paused",
        ):
            hint = "NOT READY"
        else:
            hint = "READY TO PRINT"
        fill(self.panel, *HINT_RECT, p.bg)
        text_font(
            self.panel,
            *HINT_RECT,
            hint,
            p.muted,
            p.bg,
            1,
            1,
        )

    def _draw_detail_thumb(self, entry: FileEntry) -> None:
        p = self.palette
        x, y, width, height = LARGE_THUMB_RECT
        fill(self.panel, x, y, width, height, p.card)
        if entry.large_thumbnail is not None:
            self._send_thumb(
                entry, entry.large_thumbnail, x, y,
                LARGE_THUMB_SIZE, "large",
            )
        elif entry.thumbnail is not None:
            self._send_thumb(
                entry, entry.thumbnail, x, y,
                LARGE_THUMB_SIZE, "scaled",
            )
        else:
            self._placeholder(x, y, LARGE_THUMB_SIZE)

    def _draw_confirm(self, entry: FileEntry) -> None:
        p = self.palette
        deleting = self._deleting == entry.path
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, p.bg)
        self._outline(0, 0, SCREEN_W, SCREEN_H, p.danger_border)
        fill(self.panel, 8, 8, 464, 38, p.panel)
        self._outline(8, 8, 464, 38, p.border)
        fill(self.panel, 8, 46, 464, 2, p.danger_border)
        text_font(
            self.panel, 18, 15, 444, 24,
            "DELETING..." if deleting else "DELETE FILE?",
            p.danger_border, p.panel, 2, 0,
        )
        if deleting:
            text_font(
                self.panel, 18, 62, 444, 18, "Deleting file, please wait...",
                p.text, p.bg, 2, 0,
            )
            lines = wrap_lines(detail_name(entry), 46)
            name_lines = lines[:2]
            if len(lines) > 2:
                name_lines[1] = name_lines[1][:43] + "..."
            for index, line in enumerate(name_lines):
                text_font(
                    self.panel, 18, 94 + index * 20, 444, 18, line,
                    p.accent, p.bg, 2, 0,
                )
            return
        text_font(
            self.panel, 18, 62, 444, 18, "Delete this file permanently?",
            p.text, p.bg, 2, 0,
        )
        lines = wrap_lines(detail_name(entry), 46)
        name_lines = lines[:2]
        if len(lines) > 2:
            name_lines[1] = name_lines[1][:43] + "..."
        for index, line in enumerate(name_lines):
            text_font(
                self.panel, 18, 94 + index * 20, 444, 18, line,
                p.accent, p.bg, 2, 0,
            )
        text_font(
            self.panel, 18, 146, 444, 14, "This cannot be undone.",
            p.muted, p.bg, 1, 0,
        )
        self._palette_button(
            CONFIRM_CANCEL_RECT, "CANCEL", font=2, height=18
        )
        self._palette_button(
            CONFIRM_DELETE_RECT, "DELETE", danger=True, font=2, height=18
        )

    def _update_confirm(self) -> None:
        entry = self.detail
        if entry is None:
            return
        key = (entry.path, self._deleting == entry.path)
        if self._confirm_key == key:
            return
        self._confirm_key = key
        self._draw_confirm(entry)

    def _update_detail(self) -> None:
        entry = self.detail
        if entry is None:
            return
        base_key = (
            self._detail_layout_key(entry),
            self._deleting == entry.path,
        )
        if base_key != self._detail_base_key:
            self._detail_base_key = base_key
            self._detail_thumb_key = None
            self._draw_detail_base(entry)
        if entry.large_thumbnail is not None:
            thumb_key: Optional[object] = id(entry.large_thumbnail)
        elif entry.thumbnail is not None:
            thumb_key = ("small", id(entry.thumbnail))
        else:
            thumb_key = None
        if thumb_key != self._detail_thumb_key:
            self._detail_thumb_key = thumb_key
            self._draw_detail_thumb(entry)

    def update(self) -> None:
        if self.confirm_delete and self.detail is not None:
            self._update_confirm()
        elif self.detail is not None:
            self._update_detail()
        else:
            self._update_list()

    def _open_delete_confirm(self) -> None:
        self.confirm_delete = True
        self._confirm_key = None
        self.update()

    def _close_delete_confirm(self) -> None:
        self.confirm_delete = False
        self._confirm_key = None
        self._detail_base_key = None
        self.update()

    def _begin_delete(self, ctx: ScreenContext) -> None:
        entry = self.detail
        if entry is None:
            return
        self._deleting = entry.path
        self._confirm_key = None
        ctx.delete_file(entry)
        self.update()

    def _copy_and_print_entry(
        self, entry: FileEntry, ctx: ScreenContext
    ) -> None:
        if self.state.klippy_state != "ready" or self.state.print_state in (
            "printing",
            "paused",
        ):
            self.state.messages.warning(
                "Printer is not ready to print", "Files"
            )
            return
        self._copying = entry.path
        self._draw_detail_hint(entry)
        ctx.copy_and_print_file(entry)

    def copy_finished(self, path: str, error: str = "") -> None:
        if self._copying != path:
            return
        self._copying = ""
        entry = self.detail
        if error:
            if entry is not None and entry.path == path:
                self._draw_detail_hint(entry)
            return
        self.detail = None
        self.confirm_delete = False
        self._confirm_key = None
        self._deleting = ""
        self._detail_base_key = None
        self._detail_thumb_key = None
        self._list_base_key = None
        self._list_thumbs_drawn.clear()

    def delete_finished(self, path: str, error: str = "") -> None:
        if self._deleting != path:
            return
        self._deleting = ""
        self.confirm_delete = False
        self._confirm_key = None
        if error:
            self._detail_base_key = None
            self._detail_thumb_key = None
            self.update()
            return
        if self.detail is not None and self.detail.path == path:
            self.detail = None
        self._detail_base_key = None
        self._detail_thumb_key = None
        self._list_base_key = None
        self._list_thumbs_drawn.clear()
        self.update()

    def _change_page(self, page: int, ctx: ScreenContext) -> None:
        count = self.browser.page_count(self.tab)
        self.page_index = page % count
        self.detail = None
        self.confirm_delete = False
        self._deleting = ""
        self._copying = ""
        ctx.request_files(self.tab, self.page_index)
        self._list_base_key = None
        self.update()

    def _change_tab(self, tab: int, ctx: ScreenContext) -> None:
        self.tab = tab
        self.page_index = 0
        self.detail = None
        self.confirm_delete = False
        self._deleting = ""
        self._copying = ""
        if tab == 2:
            self.browser.loaded_usb = False
        ctx.request_files(self.tab, 0)
        self._list_base_key = None
        self.update()

    def _print_entry(self, entry: FileEntry, ctx: ScreenContext) -> None:
        if self.state.klippy_state != "ready" or self.state.print_state in (
            "printing",
            "paused",
        ):
            self.state.messages.warning(
                "Printer is not ready to print", "Files"
            )
            return
        filename = strip_plr_prefix(entry.path)
        if not filename:
            self.state.messages.warning("No file selected", "Files")
            return
        filename = filename.replace('"', "'")
        ctx.run_gcode(f'SDCARD_PRINT_FILE FILENAME="{filename}"')
        self.detail = None
        ctx.show_page(Page.PRINTING)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.pressed or not event.valid():
            return False
        if self.detail is not None:
            if self.confirm_delete:
                if self._deleting == self.detail.path:
                    return True
                if _contains(CONFIRM_CANCEL_RECT, event.x, event.y):
                    self._close_delete_confirm()
                elif _contains(CONFIRM_DELETE_RECT, event.x, event.y):
                    self._begin_delete(ctx)
                return True
            if (
                self._deleting == self.detail.path
                or self._copying == self.detail.path
            ):
                return True
            if _contains(BACK_RECT, event.x, event.y):
                self.detail = None
                self.confirm_delete = False
                self._copying = ""
                self._confirm_key = None
                self._detail_base_key = None
                self._detail_thumb_key = None
                self._list_base_key = None
                self._list_thumbs_drawn.clear()
                self.update()
                return True
            if is_usb_path(self.detail.path):
                if _contains(COPY_RECT, event.x, event.y):
                    self._copy_and_print_entry(self.detail, ctx)
                    return True
            elif _contains(DELETE_RECT, event.x, event.y):
                self._open_delete_confirm()
                return True
            if _contains(PRINT_RECT, event.x, event.y):
                self._print_entry(self.detail, ctx)
                return True
            return True
        if _contains(BACK_RECT, event.x, event.y):
            ctx.return_page()
            return True
        if _contains(FILES_RECT, event.x, event.y):
            self._change_tab(0, ctx)
            return True
        if _contains(USB_RECT, event.x, event.y):
            self._change_tab(2, ctx)
            return True
        if _contains(RECENT_RECT, event.x, event.y):
            self._change_tab(1, ctx)
            return True
        if _contains(PREV_RECT, event.x, event.y):
            self._change_page(self.page_index - 1, ctx)
            return True
        if _contains(NEXT_RECT, event.x, event.y):
            self._change_page(self.page_index + 1, ctx)
            return True
        for rect, entry in self._rows:
            if not _contains(rect, event.x, event.y):
                continue
            self.detail = entry
            self.confirm_delete = False
            self._deleting = ""
            self._copying = ""
            self._confirm_key = None
            self._detail_base_key = None
            self._detail_thumb_key = None
            ctx.request_file_detail(entry)
            self.update()
            return True
        return True
