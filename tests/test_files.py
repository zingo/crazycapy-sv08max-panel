import asyncio
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from typing import Dict, List, Tuple

from crazycapy_sv08max_panel.compat.sv08max.pages import Page
from crazycapy_sv08max_panel.config import Config
from crazycapy_sv08max_panel.file_browser import (
    FileBrowser,
    FileEntry,
    Thumbnail,
    decode_png_rgba,
    primary_info,
    secondary_info,
    thumbnail_rects,
)
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.panel.protocol import TouchEvent
from crazycapy_sv08max_panel.screens.files import FilesScreen
from crazycapy_sv08max_panel.theme import rgb565
from crazycapy_sv08max_panel.themes.dark.files import (
    DARK_PALETTE,
)
from crazycapy_sv08max_panel.themes.dark.files import (
    FilesScreen as DarkFilesScreen,
)
from crazycapy_sv08max_panel.ui.app import App


def png_rgba(width: int, height: int, pixels: List[List[tuple]]) -> bytes:
    raw = bytearray()
    for row in pixels:
        raw.append(0)
        for r, g, b, a in row:
            raw.extend((r, g, b, a))
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        )
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw)))
        + chunk(b"IEND", b"")
    )


class FakePanel:
    def __init__(self) -> None:
        self.sent: List[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True

    def text(self) -> bytes:
        return b"".join(self.sent)


class FakeContext:
    def __init__(self) -> None:
        self.pages: List[Page] = []
        self.gcode: List[str] = []
        self.requests: List[tuple] = []
        self.details: List[object] = []
        self.deleted: List[object] = []
        self.copied: List[object] = []

    def show_page(self, page: Page) -> None:
        self.pages.append(page)

    def return_page(self) -> None:
        self.pages.append(Page.MAIN)

    def run_gcode(self, script: str) -> None:
        self.gcode.append(script)

    def request_files(self, tab: int, page: int) -> None:
        self.requests.append((tab, page))

    def request_file_detail(self, entry: object) -> None:
        self.details.append(entry)

    def delete_file(self, entry: object) -> None:
        self.deleted.append(entry)

    def copy_and_print_file(self, entry: object) -> None:
        self.copied.append(entry)


class FakeMoonraker:
    def __init__(self) -> None:
        self.files: List[dict] = []
        self.history: List[dict] = []
        self.metadata: Dict[str, dict] = {}
        self.assets: Dict[str, bytes] = {}
        self.directories: Dict[str, dict] = {}
        self.scan_results: Dict[str, dict] = {}
        self.scanned: List[str] = []
        self.disk_usage: Dict[str, int] = {
            "free": 11 * 1024 ** 3,
            "total": 28 * 1024 ** 3,
        }
        self.deleted: List[str] = []
        self.copied: List[Tuple[str, str]] = []
        self.fail_metadata = False
        self.fail_assets = False
        self.fail_files = False
        self.fail_disk = False
        self.fail_delete = False
        self.fail_copy = False
        self.fail_scan = False

    async def fetch_gcode_files(self) -> List[dict]:
        if self.fail_files:
            raise ConnectionError("offline")
        return self.files

    async def fetch_history(self, limit: int = 10) -> List[dict]:
        return self.history[:limit]

    async def fetch_file_metadata(self, filename: str) -> dict:
        if self.fail_metadata:
            raise ConnectionError("no metadata")
        return self.metadata.get(filename, {})

    async def fetch_gcode_asset(self, relative_path: str) -> bytes:
        if self.fail_assets:
            raise ConnectionError("no thumb")
        return self.assets.get(relative_path, b"")

    async def scan_file_metadata(self, filename: str) -> dict:
        if self.fail_scan:
            raise RuntimeError("scan failed")
        self.scanned.append(filename)
        result = self.scan_results.get(filename, self.metadata.get(filename, {}))
        if result:
            self.metadata[filename] = result
        return dict(result)

    async def fetch_directory(
        self, path: str, timeout: float = 5.0
    ) -> dict:
        if self.fail_files:
            raise ConnectionError("offline")
        return dict(self.directories.get(path, {}))

    async def fetch_disk_usage(self, path: str = "gcodes") -> dict:
        if self.fail_disk:
            raise ConnectionError("no disk")
        return dict(self.disk_usage)

    async def delete_gcode_file(self, filename: str) -> None:
        if self.fail_delete:
            raise RuntimeError("File currently in use")
        self.deleted.append(filename)

    async def copy_gcode_file(self, source: str, destination: str) -> None:
        if self.fail_copy:
            raise RuntimeError("File currently in use")
        self.copied.append((source, destination))


class PngAndRectTests(unittest.TestCase):
    def test_decode_png_rgba_and_rects(self):
        data = png_rgba(
            2,
            2,
            [
                [(255, 0, 0, 255), (0, 0, 255, 255)],
                [(0, 0, 0, 0), (0, 255, 0, 255)],
            ],
        )
        thumb = decode_png_rgba(data)
        self.assertIsNotNone(thumb)
        assert thumb is not None
        self.assertEqual((thumb.width, thumb.height), (2, 2))
        self.assertEqual(thumb.rows[0], bytes([255, 0, 0, 255, 0, 0, 255, 255]))
        self.assertEqual(thumb.rows[1][3], 0)
        bg = 0
        rects = thumbnail_rects(thumb, bg, 2, 2)
        self.assertEqual(len(rects), 3)
        self.assertFalse(any(color == bg for *_xywh, color in rects))
        scaled = thumbnail_rects(thumb, bg)
        self.assertTrue(scaled)

    def test_decode_rejects_missing_zero_corrupt_and_oversized(self):
        self.assertIsNone(decode_png_rgba(b""))
        self.assertIsNone(decode_png_rgba(b"not a png"))
        self.assertIsNone(decode_png_rgba(b"\x89PNG\r\n\x1a\n"))
        valid = png_rgba(1, 1, [[(1, 2, 3, 255)]])
        self.assertIsNotNone(decode_png_rgba(valid))
        self.assertIsNone(decode_png_rgba(valid[:20]))
        self.assertIsNone(decode_png_rgba(valid + b"x" * 300000))


class FileBrowserTests(unittest.IsolatedAsyncioTestCase):
    def make_browser(self):
        server = FakeMoonraker()
        for index in range(8):
            path = f"part{index}.gcode"
            server.files.append(
                {
                    "path": path,
                    "size": 1000 + index,
                    "modified": 100.0 + index,
                }
            )
        server.files.extend(
            [
                {"path": "notes.txt", "size": 1, "modified": 999.0},
                {"path": ".hidden.gcode", "size": 1, "modified": 999.0},
            ]
        )
        png = png_rgba(1, 1, [[(10, 20, 30, 255)]])
        for index in range(8):
            path = f"part{index}.gcode"
            server.metadata[path] = {
                "size": 1000 + index,
                "estimated_time": 60 + index,
                "layer_count": 10 + index,
                "layer_height": 0.2,
                "filament_type": "PLA",
                "slicer": "OrcaSlicer",
                "thumbnails": [
                    {"width": 64, "relative_path": f".thumbs/part{index}-64x64.png"},
                    {"width": 160, "relative_path": f".thumbs/part{index}-160x160.png"},
                ],
            }
            server.assets[f".thumbs/part{index}-64x64.png"] = png
            server.assets[f".thumbs/part{index}-160x160.png"] = png
        server.files.extend(
            [
                {
                    "path": "sda1/usb.gcode",
                    "size": 5000,
                    "modified": 300.0,
                },
                {
                    "path": "sda1/sub/nested.gcode",
                    "size": 6000,
                    "modified": 250.0,
                },
                {
                    "path": "sda1/.hidden.gcode",
                    "size": 7000,
                    "modified": 400.0,
                },
            ]
        )
        server.metadata["sda1/usb.gcode"] = {
            "size": 5000,
            "estimated_time": 180,
            "layer_count": 30,
            "layer_height": 0.2,
            "filament_type": "PETG",
            "slicer": "OrcaSlicer",
            "thumbnails": [
                {"width": 64, "relative_path": ".thumbs/usb-64x64.png"},
                {"width": 160, "relative_path": ".thumbs/usb-160x160.png"},
            ],
        }
        server.assets["sda1/.thumbs/usb-64x64.png"] = png
        server.assets["sda1/.thumbs/usb-160x160.png"] = png
        server.directories = {
            "gcodes": {
                "dirs": [
                    {"dirname": ".thumbs"},
                    {"dirname": "sda1"},
                ],
                "files": [],
            },
            "gcodes/sda1": {
                "disk_usage": {
                    "free": 400 * 1024 ** 2,
                    "total": 500 * 1024 ** 2,
                },
                "dirs": [
                    {"dirname": "sub"},
                    {"dirname": ".Trash-1000"},
                ],
                "files": [
                    {
                        "filename": "usb.gcode",
                        "size": 5000,
                        "modified": 300.0,
                    },
                    {
                        "filename": ".hidden.gcode",
                        "size": 7000,
                        "modified": 400.0,
                    },
                    {
                        "filename": ".WeDrive",
                        "size": 225,
                        "modified": 1.0,
                    },
                ],
            },
            "gcodes/sda1/sub": {
                "dirs": [],
                "files": [
                    {
                        "filename": "nested.gcode",
                        "size": 6000,
                        "modified": 250.0,
                    }
                ],
            },
        }
        server.history = [
            {
                "filename": "part7.gcode",
                "status": "completed",
                "exists": True,
                "start_time": 200.0,
                "metadata": {
                    "size": 1007,
                    "estimated_time": 67,
                    "layer_count": 17,
                    "layer_height": 0.2,
                    "filament_type": "PLA",
                    "thumbnails": [
                        {"width": 64, "relative_path": ".thumbs/part7-64x64.png"}
                    ],
                },
            },
            {
                "filename": "part7.gcode",
                "status": "cancelled",
                "exists": True,
                "metadata": {},
            },
            {
                "filename": "gone.gcode",
                "status": "completed",
                "exists": False,
                "metadata": {},
            },
            {
                "filename": "part6.gcode",
                "status": "cancelled",
                "exists": True,
                "metadata": {},
            },
        ]
        return FileBrowser(server), server

    async def test_files_paging_metadata_and_thumbnails(self):
        browser, _server = self.make_browser()
        await browser.load_page(0, 0)
        self.assertEqual(len(browser.files), 8)
        self.assertEqual(browser.files[0].path, "part7.gcode")
        self.assertEqual(browser.disk_free, 11 * 1024 ** 3)
        self.assertEqual(browser.disk_total, 28 * 1024 ** 3)
        self.assertEqual(browser.page_count(0), 2)
        first = browser.page_entries(0, 0)
        self.assertEqual(len(first), 6)
        self.assertEqual(first[0].estimated_time, 67.0)
        self.assertEqual(first[0].filament_type, "PLA")
        self.assertIsNotNone(first[0].thumbnail)
        self.assertIsNone(first[0].large_thumbnail)
        await browser.load_large_thumbnail(first[0])
        self.assertIsNotNone(first[0].large_thumbnail)
        self.assertEqual(
            primary_info(first[0]),
            "1m07s - 17 layers - 0.2mm",
        )
        self.assertEqual(secondary_info(first[0]), "PLA - 1007B - OrcaSlicer")
        second = browser.page_entries(0, 1)
        self.assertEqual(len(second), 2)

    async def test_recent_dedupes_existing_and_status(self):
        browser, _server = self.make_browser()
        await browser.load_page(1, 0)
        self.assertEqual([entry.path for entry in browser.recent], ["part7.gcode", "part6.gcode"])
        self.assertEqual(browser.recent[0].status, "completed")
        self.assertEqual(browser.recent[1].status, "cancelled")
        self.assertIn("completed", secondary_info(browser.recent[0]))

    async def test_missing_metadata_thumbnail_and_server_error_are_nonfatal(self):
        browser, server = self.make_browser()
        server.fail_metadata = True
        server.fail_assets = True
        server.fail_disk = True
        await browser.load_page(0, 0)
        self.assertEqual(browser.error, "")
        self.assertIsNone(browser.page_entries(0, 0)[0].thumbnail)
        self.assertIsNone(browser.disk_free)
        server.fail_files = True
        browser.loaded_files = False
        await browser.load_page(0, 0)
        self.assertIn("offline", browser.error)

    async def test_delete_entry_updates_lists_and_disk_and_reports_error(self):
        browser, server = self.make_browser()
        await browser.load_page(0, 0)
        await browser.load_page(1, 0)
        target = browser.files[0]
        server.disk_usage = {
            "free": 12 * 1024 ** 3,
            "total": 28 * 1024 ** 3,
        }
        await browser.delete_entry(target)
        self.assertEqual(server.deleted, [target.path])
        self.assertNotIn(target.path, [e.path for e in browser.files])
        self.assertNotIn(target.path, [e.path for e in browser.recent])
        self.assertEqual(browser.disk_free, 12 * 1024 ** 3)

        other = browser.files[0]
        server.fail_delete = True
        with self.assertRaises(RuntimeError):
            await browser.delete_entry(other)
        self.assertIn(other, browser.files)

    async def test_usb_listing_metadata_thumbnails_and_refresh(self):
        browser, server = self.make_browser()
        await browser.load_page(2, 0)
        self.assertEqual(
            [entry.path for entry in browser.usb],
            ["sda1/usb.gcode", "sda1/sub/nested.gcode"],
        )
        first = browser.usb[0]
        self.assertEqual(
            first.thumbnail_path, "sda1/.thumbs/usb-64x64.png"
        )
        self.assertEqual(
            first.large_thumbnail_path,
            "sda1/.thumbs/usb-160x160.png",
        )
        self.assertIsNotNone(first.thumbnail)
        self.assertEqual(browser.usb_disk_free, 400 * 1024 ** 2)
        self.assertEqual(browser.usb_disk_total, 500 * 1024 ** 2)
        await browser.load_large_thumbnail(first)
        self.assertIsNotNone(first.large_thumbnail)
        await browser.load_page(0, 0)
        self.assertEqual(len(browser.files), 8)
        self.assertFalse(
            any(entry.path.startswith("sda1/") for entry in browser.files)
        )
        server.directories["gcodes/sda1"]["files"].append(
            {"filename": "new.gcode", "size": 1, "modified": 500.0}
        )
        await browser.load_page(2, 0)
        self.assertNotIn("sda1/new.gcode", [e.path for e in browser.usb])
        browser.loaded_usb = False
        await browser.load_page(2, 0)
        self.assertEqual(browser.usb[0].path, "sda1/new.gcode")
        self.assertTrue(browser.usb_mounted)
        server.directories["gcodes"]["dirs"] = [{"dirname": ".thumbs"}]
        browser.loaded_usb = False
        await browser.load_page(2, 0)
        self.assertEqual(browser.usb, [])
        self.assertFalse(browser.usb_mounted)
        self.assertIsNone(browser.usb_disk_free)
        self.assertIsNone(browser.usb_disk_total)

    async def test_usb_missing_metadata_scans_for_thumbnail(self):
        browser, server = self.make_browser()
        png = server.assets["sda1/.thumbs/usb-64x64.png"]
        server.directories["gcodes/sda1"]["files"].append(
            {"filename": "scan.gcode", "size": 1234, "modified": 600.0}
        )
        server.scan_results["sda1/scan.gcode"] = {
            "size": 1234,
            "estimated_time": 90,
            "layer_count": 15,
            "layer_height": 0.2,
            "filament_type": "PETG",
            "slicer": "OrcaSlicer",
            "thumbnails": [
                {
                    "width": 64,
                    "relative_path": ".thumbs/scanned-64x64.png",
                }
            ],
        }
        server.assets["sda1/.thumbs/scanned-64x64.png"] = png
        await browser.load_page(2, 0)
        entry = next(
            item for item in browser.usb if item.path == "sda1/scan.gcode"
        )
        self.assertTrue(entry.needs_metadata_scan)
        self.assertIsNone(entry.thumbnail)
        self.assertTrue(await browser.scan_entry_metadata(entry))
        self.assertEqual(server.scanned, ["sda1/scan.gcode"])
        self.assertFalse(entry.needs_metadata_scan)
        self.assertEqual(entry.estimated_time, 90.0)
        self.assertEqual(entry.filament_type, "PETG")
        self.assertEqual(
            entry.thumbnail_path, "sda1/.thumbs/scanned-64x64.png"
        )
        self.assertIsNotNone(entry.thumbnail)
        self.assertFalse(await browser.scan_entry_metadata(entry))
        self.assertEqual(server.scanned, ["sda1/scan.gcode"])

    async def test_copy_entry_to_printer_updates_state_and_errors(self):
        browser, server = self.make_browser()
        await browser.load_page(2, 0)
        target = browser.usb[0]
        server.disk_usage = {
            "free": 10 * 1024 ** 3,
            "total": 28 * 1024 ** 3,
        }
        destination = await browser.copy_entry_to_printer(target)
        self.assertEqual(destination, "usb.gcode")
        self.assertEqual(
            server.copied, [("sda1/usb.gcode", "usb.gcode")]
        )
        self.assertFalse(browser.loaded_files)
        self.assertFalse(browser.loaded_recent)
        self.assertEqual(browser.disk_free, 10 * 1024 ** 3)
        with self.assertRaises(ValueError):
            await browser.copy_entry_to_printer(
                FileEntry(path="part0.gcode")
            )
        server.fail_copy = True
        with self.assertRaises(RuntimeError):
            await browser.copy_entry_to_printer(target)


class FilesScreenTests(unittest.TestCase):
    def make_browser(self):
        browser = FileBrowser(FakeMoonraker())
        browser.loaded_files = True
        browser.loaded_recent = True
        browser.disk_free = 11 * 1024 ** 3
        browser.disk_total = 28 * 1024 ** 3
        browser.usb_disk_free = 400 * 1024 ** 2
        browser.usb_disk_total = 500 * 1024 ** 2
        browser.files = [
            FileEntry(
                path=f"part{i}.gcode",
                size=1024 * (i + 1),
                modified=1700000000.0 + i,
                estimated_time=60 + i,
                layer_count=10 + i,
                layer_height=0.2,
                filament_type="PLA",
                slicer="OrcaSlicer",
                thumbnail=Thumbnail(1, 1, [bytes([255, 0, 0, 255])]),
                enriched=True,
                thumb_loaded=True,
            )
            for i in range(13)
        ]
        browser.recent = [
            FileEntry(
                path="part0.gcode",
                size=2048,
                status="completed",
                filament_type="PLA",
                thumbnail=None,
                enriched=True,
                thumb_loaded=True,
            )
        ]
        browser.usb = [
            FileEntry(
                path="sda1/usb.gcode",
                size=2048,
                modified=1700000000.0,
                estimated_time=120,
                layer_count=20,
                layer_height=0.2,
                filament_type="PETG",
                slicer="OrcaSlicer",
                thumbnail=Thumbnail(1, 1, [bytes([255, 0, 0, 255])]),
                enriched=True,
                thumb_loaded=True,
            )
        ]
        browser.revision = 1
        return browser

    def test_header_draw_and_standard_geometry(self):
        panel = FakePanel()
        browser = self.make_browser()
        state = PrinterState()
        screen = FilesScreen(panel, state, browser)
        screen.update()
        sent = panel.text()
        for label in (
            b'"BACK"',
            b'"FILES"',
            b'"USB"',
            b'"RECENT"',
            b'"<"',
            b'">"',
            b'"PAGE 1/3"',
        ):
            self.assertIn(label, sent)
        self.assertIn(b'xstr 10,18,66,12,1,', sent)
        self.assertIn(b'fill 8,10,70,28,', sent)
        self.assertIn(b'fill 152,10,58,28,', sent)
        self.assertIn(b'fill 8,42,464,2,', sent)
        self.assertEqual(screen._rows[0][0], (8, 47, 228, 66))
        self.assertIn(b"FREE 11.0GB / 28.0GB", sent)
        self.assertNotIn(b"fill 213,256", sent)
        self.assertNotIn(b"< 1/3 >", sent)

    def test_stock_palette_uses_stock_grey(self):
        panel = FakePanel()
        browser = self.make_browser()
        screen = FilesScreen(panel, PrinterState(), browser)
        screen.update()
        sent = panel.text()
        self.assertEqual(FilesScreen.palette.bg, rgb565(57, 60, 65))
        self.assertEqual(FilesScreen.palette.card, rgb565(49, 48, 49))
        self.assertEqual(FilesScreen.palette.button, rgb565(98, 101, 106))
        self.assertIn(f"fill 0,0,480,272,{FilesScreen.palette.bg}".encode(), sent)
        self.assertIn(f"fill 8,47,228,66,{FilesScreen.palette.card}".encode(), sent)

    def test_dark_palette_differs(self):
        panel = FakePanel()
        browser = self.make_browser()
        screen = DarkFilesScreen(panel, PrinterState(), browser)
        screen.update()
        sent = panel.text()
        self.assertIn(f"fill 0,0,480,272,{DARK_PALETTE.bg}".encode(), sent)
        self.assertNotEqual(DARK_PALETTE.bg, FilesScreen.palette.bg)

    def test_click_back_tabs_and_pages_request_data(self):
        panel = FakePanel()
        browser = self.make_browser()
        screen = FilesScreen(panel, PrinterState(), browser)
        screen.update()
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(20, 20, True), ctx))
        self.assertEqual(ctx.pages, [Page.MAIN])
        self.assertTrue(screen.handle_touch(TouchEvent(100, 20, True), ctx))
        self.assertEqual(ctx.requests[-1], (0, 0))
        self.assertTrue(screen.handle_touch(TouchEvent(250, 20, True), ctx))
        self.assertEqual(ctx.requests[-1], (1, 0))
        self.assertEqual(screen.tab, 1)
        self.assertTrue(screen.handle_touch(TouchEvent(100, 20, True), ctx))
        self.assertEqual(ctx.requests[-1], (0, 0))
        self.assertTrue(screen.handle_touch(TouchEvent(175, 20, True), ctx))
        self.assertEqual(ctx.requests[-1], (2, 0))
        self.assertEqual(screen.tab, 2)
        self.assertTrue(screen.handle_touch(TouchEvent(100, 20, True), ctx))
        self.assertEqual(ctx.requests[-1], (0, 0))
        self.assertTrue(screen.handle_touch(TouchEvent(400, 20, True), ctx))
        self.assertEqual(ctx.requests[-1], (0, 2))
        self.assertEqual(screen.page_index, 2)
        self.assertTrue(screen.handle_touch(TouchEvent(440, 20, True), ctx))
        self.assertEqual(ctx.requests[-1], (0, 0))
        self.assertEqual(screen.page_index, 0)

    def test_item_opens_detail_and_print_button_checks_state(self):
        panel = FakePanel()
        browser = self.make_browser()
        state = PrinterState()
        state.klippy_state = "ready"
        state.print_state = "standby"
        screen = FilesScreen(panel, state, browser)
        screen.update()
        panel.sent.clear()
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(20, 60, True), ctx))
        self.assertEqual(ctx.gcode, [])
        self.assertEqual(len(ctx.details), 1)
        self.assertIsNotNone(screen.detail)
        detail_text = panel.text()
        for expected in (
            b'"FILE DETAILS"',
            b'"BACK"',
            b'"DELETE"',
            b'"PRINT"',
            b'"part0"',
            b'"Time"',
            b'"Layers"',
            b'"Material"',
            b'"Size"',
            b'"Slicer"',
            b'"Modified"',
        ):
            self.assertIn(expected, detail_text)
        panel.sent.clear()
        screen.update()
        self.assertEqual(panel.text(), b"")
        screen.detail.large_thumbnail = Thumbnail(1, 1, [bytes([1, 2, 3, 255])])
        panel.sent.clear()
        screen.update()
        thumb_text = panel.text()
        self.assertNotIn(b'"FILE DETAILS"', thumb_text)
        self.assertNotIn(b'"PRINT"', thumb_text)
        self.assertIn(b"fill 20,50,160,160,", thumb_text)
        self.assertTrue(screen.handle_touch(TouchEvent(380, 230, True), ctx))
        self.assertEqual(
            ctx.gcode, ['SDCARD_PRINT_FILE FILENAME="part0.gcode"']
        )
        self.assertEqual(ctx.pages, [Page.PRINTING])

        state.print_state = "printing"
        screen.reset()
        screen.update()
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(20, 60, True), ctx)
        screen.handle_touch(TouchEvent(380, 230, True), ctx)
        self.assertEqual(ctx.gcode, [])
        self.assertEqual(
            state.messages.current.text, "Printer is not ready to print"
        )

    def test_detail_back_returns_to_list(self):
        panel = FakePanel()
        browser = self.make_browser()
        screen = FilesScreen(panel, PrinterState(), browser)
        screen.update()
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(20, 60, True), ctx)
        self.assertIsNotNone(screen.detail)
        panel.sent.clear()
        screen.handle_touch(TouchEvent(20, 20, True), ctx)
        self.assertIsNone(screen.detail)
        self.assertIn(b'"FILES"', panel.text())

    def test_delete_confirm_and_finish_paths(self):
        panel = FakePanel()
        browser = self.make_browser()
        state = PrinterState()
        state.klippy_state = "ready"
        state.print_state = "standby"
        screen = FilesScreen(panel, state, browser)
        screen.update()
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(20, 60, True), ctx)
        self.assertIsNotNone(screen.detail)
        panel.sent.clear()
        self.assertTrue(screen.handle_touch(TouchEvent(60, 230, True), ctx))
        self.assertTrue(screen.confirm_delete)
        self.assertEqual(ctx.deleted, [])
        confirm_text = panel.text()
        self.assertIn(b'"DELETE FILE?"', confirm_text)
        self.assertIn(b'"CANCEL"', confirm_text)
        self.assertIn(b'"part0"', confirm_text)
        self.assertIn(b'"This cannot be undone."', confirm_text)
        self.assertNotIn(b'"PRINT"', confirm_text)
        panel.sent.clear()
        screen.handle_touch(TouchEvent(440, 80, True), ctx)
        self.assertEqual(ctx.gcode, [])
        self.assertEqual(ctx.deleted, [])
        screen.handle_touch(TouchEvent(100, 230, True), ctx)
        self.assertFalse(screen.confirm_delete)
        self.assertIsNotNone(screen.detail)
        self.assertIn(b'"FILE DETAILS"', panel.text())
        screen.handle_touch(TouchEvent(60, 230, True), ctx)
        panel.sent.clear()
        screen.handle_touch(TouchEvent(350, 230, True), ctx)
        self.assertEqual(ctx.deleted, [screen.detail])
        self.assertEqual(screen._deleting, "part0.gcode")
        self.assertIn(b'"DELETING..."', panel.text())
        screen.handle_touch(TouchEvent(440, 80, True), ctx)
        self.assertEqual(ctx.gcode, [])
        panel.sent.clear()
        screen.delete_finished("part0.gcode", "busy")
        self.assertIsNotNone(screen.detail)
        self.assertEqual(screen._deleting, "")
        self.assertIn(b'"FILE DETAILS"', panel.text())
        self.assertIn(b'"READY TO PRINT"', panel.text())
        self.assertNotIn(b'"DELETING..."', panel.text())
        screen.handle_touch(TouchEvent(60, 230, True), ctx)
        screen.handle_touch(TouchEvent(350, 230, True), ctx)
        self.assertEqual(len(ctx.deleted), 2)
        panel.sent.clear()
        screen.delete_finished("part0.gcode", "")
        self.assertIsNone(screen.detail)
        self.assertIn(b'"FILES"', panel.text())

    def test_usb_detail_copy_and_print_and_back_keeps_page(self):
        panel = FakePanel()
        browser = self.make_browser()
        browser.usb = [
            FileEntry(
                path=f"sda1/usb{i}.gcode",
                size=2048,
                modified=1700000000.0 + i,
                estimated_time=120,
                layer_count=20,
                layer_height=0.2,
                filament_type="PETG",
                slicer="OrcaSlicer",
                enriched=True,
                thumb_loaded=True,
            )
            for i in range(72)
        ]
        state = PrinterState()
        state.klippy_state = "ready"
        state.print_state = "standby"
        screen = FilesScreen(panel, state, browser)
        screen.tab = 2
        screen.page_index = 11
        screen.update()
        self.assertIn(b'"PAGE 12/12"', panel.text())
        self.assertIn(b"FREE 400MB / 500MB", panel.text())
        self.assertNotIn(b"FREE 11.0GB / 28.0GB", panel.text())
        ctx = FakeContext()
        self.assertTrue(screen.handle_touch(TouchEvent(20, 60, True), ctx))
        self.assertEqual(screen.page_index, 11)
        self.assertEqual(len(ctx.details), 1)
        detail_text = panel.text()
        self.assertIn(b'"COPY + PRINT"', detail_text)
        self.assertIn(b'"PRINT"', detail_text)
        self.assertNotIn(b'"DELETE"', detail_text)
        panel.sent.clear()
        self.assertTrue(screen.handle_touch(TouchEvent(60, 230, True), ctx))
        self.assertEqual(ctx.copied, [screen.detail])
        copied_path = screen.detail.path
        self.assertEqual(screen._copying, copied_path)
        self.assertIn(b'"COPYING..."', panel.text())
        screen.handle_touch(TouchEvent(380, 230, True), ctx)
        self.assertEqual(ctx.gcode, [])
        panel.sent.clear()
        screen.copy_finished(copied_path, "File currently in use")
        self.assertEqual(screen._copying, "")
        self.assertIsNotNone(screen.detail)
        self.assertIn(b'"READY TO PRINT"', panel.text())
        self.assertNotIn(b'"COPYING..."', panel.text())
        panel.sent.clear()
        screen.handle_touch(TouchEvent(20, 20, True), ctx)
        self.assertIsNone(screen.detail)
        self.assertEqual(screen.page_index, 11)
        self.assertIn(b'"PAGE 12/12"', panel.text())
        screen.handle_touch(TouchEvent(20, 60, True), ctx)
        screen.handle_touch(TouchEvent(60, 230, True), ctx)
        panel.sent.clear()
        screen.copy_finished(copied_path, "")
        self.assertIsNone(screen.detail)

        state.print_state = "printing"
        screen.reset()
        self.assertEqual(screen.tab, 2)
        self.assertEqual(screen.page_index, 11)
        screen.update()
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(20, 60, True), ctx)
        screen.handle_touch(TouchEvent(60, 230, True), ctx)
        self.assertEqual(ctx.copied, [])
        self.assertEqual(
            state.messages.current.text, "Printer is not ready to print"
        )

    def test_detail_and_delete_preserve_page_and_reset_preserves_tab(self):
        panel = FakePanel()
        browser = self.make_browser()
        state = PrinterState()
        state.klippy_state = "ready"
        state.print_state = "standby"
        screen = FilesScreen(panel, state, browser)
        screen.page_index = 2
        screen.update()
        panel.sent.clear()
        ctx = FakeContext()
        screen.handle_touch(TouchEvent(20, 60, True), ctx)
        screen.handle_touch(TouchEvent(20, 20, True), ctx)
        self.assertEqual(screen.page_index, 2)
        self.assertIn(b'"PAGE 3/3"', panel.text())

        screen.handle_touch(TouchEvent(20, 60, True), ctx)
        delete_path = screen.detail.path
        screen.handle_touch(TouchEvent(60, 230, True), ctx)
        screen.handle_touch(TouchEvent(350, 230, True), ctx)
        panel.sent.clear()
        screen.delete_finished(delete_path, "")
        self.assertIsNone(screen.detail)
        self.assertEqual(screen.page_index, 2)
        self.assertIn(b'"PAGE 3/3"', panel.text())

        screen.tab = 2
        screen.page_index = 1
        screen.reset()
        self.assertEqual(screen.tab, 2)
        self.assertEqual(screen.page_index, 1)

    def test_loading_error_empty_and_missing_thumbnail_states(self):
        panel = FakePanel()
        browser = self.make_browser()
        browser.files = []
        browser.recent = []
        state = PrinterState()
        screen = FilesScreen(panel, state, browser)
        panel.sent.clear()
        screen.update()
        self.assertIn(b"No G-code files found", panel.text())
        browser.error = "offline"
        screen._list_base_key = None
        panel.sent.clear()
        screen.update()
        self.assertIn(b"File list unavailable", panel.text())
        browser.error = ""
        browser.loading = True
        screen._list_base_key = None
        panel.sent.clear()
        screen.update()
        self.assertIn(b"Loading files...", panel.text())
        browser.loading = False
        browser.files = [FileEntry(path="x.gcode", thumbnail=None)]
        screen._list_base_key = None
        screen.tab = 0
        screen.page_index = 0
        panel.sent.clear()
        screen.update()
        self.assertTrue(panel.sent)
        browser.usb = []
        browser.usb_mounted = False
        screen.tab = 2
        screen._list_base_key = None
        panel.sent.clear()
        screen.update()
        self.assertIn(b"No USB disk found", panel.text())
        browser.usb_mounted = True
        screen._list_base_key = None
        panel.sent.clear()
        screen.update()
        self.assertIn(b"No USB G-code files", panel.text())


class AppFilesTests(unittest.IsolatedAsyncioTestCase):
    async def test_show_files_page_fetches_and_renders(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "stock"
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            state = PrinterState()
            app = App(config, state)
            png = png_rgba(1, 1, [[(10, 20, 30, 255)]])
            files: List[Dict[str, object]] = [
                {
                    "path": "demo.gcode",
                    "size": 2048,
                    "modified": 10.0,
                }
            ]

            async def fetch_files():
                return files

            async def fetch_meta(filename: str):
                return {
                    "size": 2048,
                    "estimated_time": 125,
                    "layer_count": 20,
                    "layer_height": 0.2,
                    "filament_type": "PLA",
                    "slicer": "OrcaSlicer",
                    "thumbnails": [
                        {"width": 64, "relative_path": ".thumbs/demo-64x64.png"}
                    ],
                }

            async def fetch_history(limit: int = 10):
                return []

            async def fetch_asset(relative_path: str):
                return png

            async def fetch_disk():
                return {"free": 11 * 1024 ** 3, "total": 28 * 1024 ** 3}

            app.moonraker.fetch_gcode_files = fetch_files  # type: ignore[method-assign]
            app.moonraker.fetch_file_metadata = fetch_meta  # type: ignore[method-assign]
            app.moonraker.fetch_history = fetch_history  # type: ignore[method-assign]
            app.moonraker.fetch_gcode_asset = fetch_asset  # type: ignore[method-assign]
            app.moonraker.fetch_disk_usage = fetch_disk  # type: ignore[method-assign]
            fake = FakePanel()
            app.panel = fake
            app.files_screen.panel = fake
            app.show_page(Page.FILES)
            for _ in range(10):
                await asyncio.sleep(0)
                if not app._tasks:
                    break
            self.assertEqual(app._current_page, Page.FILES)
            self.assertEqual(len(app.file_browser.files), 1)
            self.assertIsNotNone(app.file_browser.files[0].thumbnail)
            sent = fake.text()
            self.assertIn(b'"demo"', sent)
            self.assertIn(b"2m05s - 20 layers - 0.2mm", sent)
            self.assertIn(b"PLA - 2KB - OrcaSlicer", sent)
            self.assertIn(b"FREE 11.0GB / 28.0GB", sent)


    async def test_delete_file_success_and_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "stock"
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            state = PrinterState()
            app = App(config, state)
            entry = FileEntry(path="demo.gcode")
            app.file_browser.files = [entry]
            app.file_browser.recent = [entry]
            calls: List[str] = []

            async def delete_gcode_file(filename: str):
                calls.append(filename)
                if len(calls) > 1:
                    raise RuntimeError("File currently in use")

            async def fetch_disk():
                return {"free": 12 * 1024 ** 3, "total": 28 * 1024 ** 3}

            app.moonraker.delete_gcode_file = delete_gcode_file  # type: ignore[method-assign]
            app.moonraker.fetch_disk_usage = fetch_disk  # type: ignore[method-assign]
            app.files_screen.detail = entry
            app.files_screen._deleting = entry.path
            app.delete_file(entry)
            for _ in range(20):
                await asyncio.sleep(0)
                if not app._tasks:
                    break
            self.assertEqual(calls, ["demo.gcode"])
            self.assertIsNone(app.files_screen.detail)
            self.assertEqual(app.file_browser.files, [])
            self.assertEqual(app.file_browser.recent, [])
            self.assertEqual(app.file_browser.disk_free, 12 * 1024 ** 3)

            app.file_browser.files = [entry]
            app.files_screen.detail = entry
            app.files_screen._deleting = entry.path
            app.delete_file(entry)
            for _ in range(20):
                await asyncio.sleep(0)
                if not app._tasks:
                    break
            self.assertEqual(len(calls), 2)
            self.assertIsNotNone(app.files_screen.detail)
            self.assertEqual(app.files_screen._deleting, "")
            self.assertEqual(
                state.messages.current.text, "Delete failed: File currently in use"
            )


    async def test_usb_background_metadata_scan_updates_page(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "stock"
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            state = PrinterState()
            state.klippy_state = "ready"
            state.print_state = "standby"
            app = App(config, state)
            png = png_rgba(1, 1, [[(10, 20, 30, 255)]])
            scanned: List[str] = []

            async def fetch_directory(path: str, timeout: float = 5.0):
                if path == "gcodes":
                    return {
                        "dirs": [{"dirname": "sda1"}],
                        "files": [],
                    }
                if path == "gcodes/sda1":
                    return {
                        "dirs": [],
                        "files": [
                            {
                                "filename": "usb.gcode",
                                "size": 2048,
                                "modified": 10.0,
                            }
                        ],
                        "disk_usage": {
                            "free": 400 * 1024 ** 2,
                            "total": 500 * 1024 ** 2,
                        },
                    }
                return {}

            async def fetch_meta(filename: str):
                return {}

            async def scan_meta(filename: str):
                scanned.append(filename)
                return {
                    "size": 2048,
                    "estimated_time": 90,
                    "layer_count": 15,
                    "layer_height": 0.2,
                    "filament_type": "PETG",
                    "slicer": "OrcaSlicer",
                    "thumbnails": [
                        {
                            "width": 64,
                            "relative_path": ".thumbs/usb-64x64.png",
                        }
                    ],
                }

            async def fetch_asset(relative_path: str):
                return png

            async def fetch_disk():
                return {"free": 11 * 1024 ** 3, "total": 28 * 1024 ** 3}

            app.moonraker.fetch_directory = fetch_directory  # type: ignore[method-assign]
            app.moonraker.fetch_file_metadata = fetch_meta  # type: ignore[method-assign]
            app.moonraker.scan_file_metadata = scan_meta  # type: ignore[method-assign]
            app.moonraker.fetch_gcode_asset = fetch_asset  # type: ignore[method-assign]
            app.moonraker.fetch_disk_usage = fetch_disk  # type: ignore[method-assign]
            fake = FakePanel()
            app.panel = fake
            app.files_screen.panel = fake
            app.files_screen.tab = 2
            app.show_page(Page.FILES)
            for _ in range(100):
                await asyncio.sleep(0)
                if not app._tasks:
                    break
            self.assertEqual(app._current_page, Page.FILES)
            self.assertEqual(scanned, ["sda1/usb.gcode"])
            entry = app.file_browser.usb[0]
            self.assertEqual(entry.estimated_time, 90.0)
            self.assertIsNotNone(entry.thumbnail)
            sent = fake.text()
            self.assertIn(b"1m30s - 15 layers - 0.2mm", sent)
            self.assertIn(b"PETG - 2KB - OrcaSlicer", sent)
            self.assertIn(b"FREE 400MB / 500MB", sent)

    async def test_copy_and_print_file_success_and_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config()
            config.ui.theme = "stock"
            config.ui.theme_file = str(Path(directory) / "panel.cfg")
            state = PrinterState()
            state.klippy_state = "ready"
            state.print_state = "standby"
            app = App(config, state)
            entry = FileEntry(path="sda1/usb.gcode")
            calls: List[Tuple[str, str]] = []
            scripts: List[str] = []
            pages: List[Page] = []

            async def copy_gcode_file(source: str, destination: str):
                calls.append((source, destination))
                if len(calls) > 1:
                    raise RuntimeError("File currently in use")

            async def fetch_disk():
                return {"free": 12 * 1024 ** 3, "total": 28 * 1024 ** 3}

            app.moonraker.copy_gcode_file = copy_gcode_file  # type: ignore[method-assign]
            app.moonraker.fetch_disk_usage = fetch_disk  # type: ignore[method-assign]
            app.run_gcode = scripts.append  # type: ignore[method-assign]
            app.show_page = pages.append  # type: ignore[method-assign]
            app.files_screen.detail = entry
            app.files_screen._copying = entry.path
            app.copy_and_print_file(entry)
            for _ in range(20):
                await asyncio.sleep(0)
                if not app._tasks:
                    break
            self.assertEqual(
                calls, [("sda1/usb.gcode", "usb.gcode")]
            )
            self.assertEqual(
                scripts, ['SDCARD_PRINT_FILE FILENAME="usb.gcode"']
            )
            self.assertEqual(pages, [Page.PRINTING])
            self.assertIsNone(app.files_screen.detail)
            self.assertEqual(app.file_browser.disk_free, 12 * 1024 ** 3)

            app.files_screen.detail = entry
            app.files_screen._copying = entry.path
            app.copy_and_print_file(entry)
            for _ in range(20):
                await asyncio.sleep(0)
                if not app._tasks:
                    break
            self.assertEqual(len(calls), 2)
            self.assertEqual(len(scripts), 1)
            self.assertIsNotNone(app.files_screen.detail)
            self.assertEqual(app.files_screen._copying, "")
            self.assertEqual(
                state.messages.current.text,
                "Copy failed: File currently in use",
            )

            state.messages.dismiss()
            state.print_state = "printing"
            app.files_screen.detail = entry
            app.files_screen._copying = entry.path
            app.copy_and_print_file(entry)
            for _ in range(20):
                await asyncio.sleep(0)
                if not app._tasks:
                    break
            self.assertEqual(len(calls), 2)
            self.assertEqual(len(scripts), 1)
            self.assertEqual(
                state.messages.current.text,
                "Printer is not ready to print",
            )
