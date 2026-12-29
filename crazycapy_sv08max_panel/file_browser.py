"""Moonraker file/history data, PNG thumbnails, and compact draw commands."""

from __future__ import annotations

import asyncio
import logging
import re
import struct
import zlib
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger(__name__)

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_MAX_PNG_BYTES = 256 * 1024
_MAX_THUMBNAIL_PIXELS = 256 * 256
_FILES_PER_PAGE = 6
_RECENT_LIMIT = 10
_RECENT_FETCH = 50


def is_usb_path(path: str) -> bool:
    root = path.lstrip("/").split("/", 1)[0]
    return len(root) >= 4 and root.startswith("sd") and root[2].isalpha() and root[3:].isdigit()


@dataclass
class Thumbnail:
    width: int
    height: int
    rows: List[bytes]

    @property
    def pixel_count(self) -> int:
        return self.width * self.height


@dataclass
class FileEntry:
    path: str
    size: int = 0
    modified: float = 0.0
    estimated_time: Optional[float] = None
    layer_count: Optional[int] = None
    layer_height: Optional[float] = None
    filament_type: str = ""
    slicer: str = ""
    status: str = ""
    thumbnail_path: str = ""
    thumbnail: Optional[Thumbnail] = None
    large_thumbnail: Optional[Thumbnail] = None
    large_thumbnail_path: str = ""
    enriched: bool = False
    thumb_loaded: bool = False
    large_thumb_loaded: bool = False
    needs_metadata_scan: bool = False

    @property
    def stem(self) -> str:
        name = self.path.rsplit("/", 1)[-1]
        return name[:-6] if name.lower().endswith(".gcode") else name


def parse_gcode_footprint(
    data: bytes,
) -> Optional[Tuple[float, float, float, float]]:
    text = data.decode("utf-8", "ignore")
    xs: List[float] = []
    ys: List[float] = []
    for line in text.splitlines():
        if "EXCLUDE_OBJECT_DEFINE" not in line or "POLYGON=" not in line:
            continue
        start = line.find("POLYGON=")
        polygon = line[start + len("POLYGON=") :]
        for x_text, y_text in re.findall(
            r"\[\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\]",
            polygon,
        ):
            try:
                x = float(x_text)
                y = float(y_text)
            except ValueError:
                continue
            if -100.0 <= x <= 1000.0 and -100.0 <= y <= 1000.0:
                xs.append(x)
                ys.append(y)
    if not xs or not ys:
        return None
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    if x1 <= x0 or y1 <= y0:
        return None
    return x0, x1, y0, y1


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter(raw: bytes, width: int, height: int, channels: int) -> Optional[List[bytearray]]:
    stride = width * channels
    if len(raw) < height * (stride + 1):
        return None
    rows: List[bytearray] = []
    previous = bytearray(stride)
    pos = 0
    for _ in range(height):
        filter_type = raw[pos]
        pos += 1
        row = bytearray(raw[pos : pos + stride])
        pos += stride
        if filter_type == 0:
            pass
        elif filter_type == 1:
            for index in range(channels, stride):
                row[index] = (row[index] + row[index - channels]) & 0xFF
        elif filter_type == 2:
            for index in range(stride):
                row[index] = (row[index] + previous[index]) & 0xFF
        elif filter_type == 3:
            for index in range(stride):
                left = row[index - channels] if index >= channels else 0
                row[index] = (row[index] + ((left + previous[index]) >> 1)) & 0xFF
        elif filter_type == 4:
            for index in range(stride):
                left = row[index - channels] if index >= channels else 0
                up = previous[index]
                upper_left = previous[index - channels] if index >= channels else 0
                row[index] = (row[index] + _paeth(left, up, upper_left)) & 0xFF
        else:
            return None
        rows.append(row)
        previous = row
    return rows


def decode_png_rgba(data: bytes, max_pixels: int = _MAX_THUMBNAIL_PIXELS) -> Optional[Thumbnail]:
    if not data or len(data) > _MAX_PNG_BYTES or not data.startswith(_PNG_SIGNATURE):
        return None
    pos = len(_PNG_SIGNATURE)
    width = height = bit_depth = color_type = interlace = 0
    idat = bytearray()
    palette: Optional[bytes] = None
    transparency: Optional[bytes] = None
    try:
        while pos + 8 <= len(data):
            length, chunk_type = struct.unpack(">I4s", data[pos : pos + 8])
            pos += 8
            if length > len(data) - pos - 4:
                return None
            payload = data[pos : pos + length]
            pos += length + 4
            if chunk_type == b"IHDR":
                if length != 13:
                    return None
                (
                    width,
                    height,
                    bit_depth,
                    color_type,
                    compression,
                    filter_method,
                    interlace,
                ) = struct.unpack(">IIBBBBB", payload)
                if compression != 0 or filter_method != 0:
                    return None
            elif chunk_type == b"PLTE":
                palette = payload
            elif chunk_type == b"tRNS":
                transparency = payload
            elif chunk_type == b"IDAT":
                idat.extend(payload)
            elif chunk_type == b"IEND":
                break
        if (
            width <= 0
            or height <= 0
            or width * height > max_pixels
            or bit_depth != 8
            or interlace != 0
            or color_type not in (2, 3, 6)
            or not idat
        ):
            return None
        channels = {2: 3, 3: 1, 6: 4}[color_type]
        if color_type == 3 and (palette is None or len(palette) % 3 != 0):
            return None
        palette_bytes = palette or b""
        raw = zlib.decompress(bytes(idat))
        rows = _unfilter(raw, width, height, channels)
        if rows is None:
            return None
        rgba_rows: List[bytes] = []
        for row in rows:
            if color_type == 6:
                rgba_rows.append(bytes(row))
            elif color_type == 2:
                out = bytearray(width * 4)
                for x in range(width):
                    out[x * 4 : x * 4 + 3] = row[x * 3 : x * 3 + 3]
                    out[x * 4 + 3] = 255
                rgba_rows.append(bytes(out))
            else:
                out = bytearray(width * 4)
                palette_entries = len(palette_bytes) // 3
                for x in range(width):
                    index = row[x]
                    if index >= palette_entries:
                        return None
                    out[x * 4 : x * 4 + 3] = palette_bytes[index * 3 : index * 3 + 3]
                    out[x * 4 + 3] = (
                        transparency[index]
                        if transparency is not None and index < len(transparency)
                        else 255
                    )
                rgba_rows.append(bytes(out))
        return Thumbnail(width, height, rgba_rows)
    except (ValueError, struct.error, zlib.error, OverflowError):
        return None


def _rgb565_to_rgb(color: int) -> Tuple[int, int, int]:
    r = (color >> 11) & 0x1F
    g = (color >> 5) & 0x3F
    b = color & 0x1F
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))


def _rgb_to_565(r: int, g: int, b: int) -> int:
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def thumbnail_rects(
    thumb: Thumbnail,
    background: int,
    width: int = 64,
    height: int = 64,
) -> List[Tuple[int, int, int, int, int]]:
    bg_r, bg_g, bg_b = _rgb565_to_rgb(background)
    grid: List[List[int]] = []
    for y in range(height):
        sy = min(thumb.height - 1, y * thumb.height // height)
        row = thumb.rows[sy]
        colors: List[int] = []
        for x in range(width):
            sx = min(thumb.width - 1, x * thumb.width // width)
            offset = sx * 4
            r = row[offset]
            g = row[offset + 1]
            b = row[offset + 2]
            alpha = row[offset + 3]
            if alpha == 0:
                colors.append(background)
                continue
            if alpha != 255:
                r = (r * alpha + bg_r * (255 - alpha) + 127) // 255
                g = (g * alpha + bg_g * (255 - alpha) + 127) // 255
                b = (b * alpha + bg_b * (255 - alpha) + 127) // 255
            colors.append(_rgb_to_565(r, g, b))
        grid.append(colors)
    rects: List[Tuple[int, int, int, int, int]] = []
    open_rects: Dict[Tuple[int, int, int], int] = {}

    def close(rect: Tuple[int, int, int], y: int) -> None:
        x, w, color = rect
        start_y = open_rects.pop(rect)
        rects.append((x, start_y, w, y - start_y, color))

    for y, colors in enumerate(grid):
        runs: Dict[Tuple[int, int, int], bool] = {}
        x = 0
        while x < width:
            color = colors[x]
            if color == background:
                x += 1
                continue
            end = x + 1
            while end < width and colors[end] == color:
                end += 1
            runs[(x, end - x, color)] = True
            x = end
        for rect in list(open_rects):
            if rect not in runs:
                close(rect, y)
        for rect in runs:
            if rect not in open_rects:
                open_rects[rect] = y
    for rect in list(open_rects):
        close(rect, height)
    return rects


def size_text(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f}MB"
    if size >= 1024:
        return f"{size / 1024:.0f}KB"
    return f"{size}B"


def _storage_text(value: float) -> str:
    if value >= 1024**3:
        return f"{value / (1024**3):.1f}GB"
    if value >= 1024**2:
        return f"{value / (1024**2):.0f}MB"
    if value >= 1024:
        return f"{value / 1024:.0f}KB"
    return f"{int(value)}B"


def disk_usage_text(free: Optional[int], total: Optional[int] = None) -> str:
    if free is None or free < 0:
        return "FREE --"
    if total is not None and total > 0:
        return f"FREE {_storage_text(free)} / {_storage_text(total)}"
    return f"FREE {_storage_text(free)}"


def duration_text(seconds: Optional[float]) -> str:
    if seconds is None or seconds <= 0:
        return "--"
    total = int(round(seconds))
    hours, rem = divmod(total, 3600)
    minutes, sec = divmod(rem, 60)
    if hours:
        return f"{hours}h{minutes:02d}m"
    if minutes:
        return f"{minutes}m{sec:02d}s"
    return f"{sec}s"


def _name_text(stem: str) -> str:
    prefix = "Sovol SV08 MAX_"
    value = stem[len(prefix) :] if stem.startswith(prefix) else stem
    value = value.replace("_", " ")
    if len(value) > 23:
        return value[:20] + "..."
    return value


def primary_info(entry: FileEntry) -> str:
    duration = duration_text(entry.estimated_time)
    layers = f"{entry.layer_count} layers" if entry.layer_count else "? layers"
    height = f"{entry.layer_height:g}mm" if entry.layer_height is not None else "?mm"
    return f"{duration} - {layers} - {height}"


def secondary_info(entry: FileEntry) -> str:
    material = entry.filament_type or "?"
    size = size_text(entry.size)
    if entry.status:
        return f"{material} - {size} - {entry.status}"
    return f"{material} - {size} - {entry.slicer or '?'}"


def display_name(entry: FileEntry) -> str:
    return _name_text(entry.stem)


def detail_name(entry: FileEntry) -> str:
    prefix = "Sovol SV08 MAX_"
    stem = entry.stem
    if stem.startswith(prefix):
        stem = stem[len(prefix) :]
    return stem.replace("_", " ")


class FileBrowser:
    def __init__(self, moonraker: Any) -> None:
        self.moonraker = moonraker
        self.files: List[FileEntry] = []
        self.recent: List[FileEntry] = []
        self.usb: List[FileEntry] = []
        self.loaded_files = False
        self.loaded_recent = False
        self.loaded_usb = False
        self.usb_mounted = False
        self.loading = False
        self.error = ""
        self.disk_free: Optional[int] = None
        self.disk_total: Optional[int] = None
        self.usb_disk_free: Optional[int] = None
        self.usb_disk_total: Optional[int] = None
        self.revision = 0

    def source(self, tab: int) -> List[FileEntry]:
        if tab == 0:
            return self.files
        if tab == 2:
            return self.usb
        return self.recent

    def page_count(self, tab: int, per_page: int = _FILES_PER_PAGE) -> int:
        count = len(self.source(tab))
        return max(1, (count + per_page - 1) // per_page)

    def page_entries(self, tab: int, page: int, per_page: int = _FILES_PER_PAGE) -> List[FileEntry]:
        source = self.source(tab)
        start = max(0, page) * per_page
        return source[start : start + per_page]

    def _file_entry(self, raw: dict) -> FileEntry:
        path = str(raw.get("path") or "")
        return FileEntry(
            path=path,
            size=int(raw.get("size") or 0),
            modified=float(raw.get("modified") or 0.0),
        )

    def _recent_entry(self, job: dict) -> FileEntry:
        filename = str(job.get("filename") or "")
        metadata: dict = {}
        raw_metadata = job.get("metadata")
        if isinstance(raw_metadata, dict):
            metadata = raw_metadata
        entry = FileEntry(
            path=filename,
            size=int(metadata.get("size") or 0),
            modified=float(job.get("end_time") or job.get("start_time") or 0.0),
            status=str(job.get("status") or ""),
        )
        self._apply_metadata(entry, metadata)
        return entry

    def _apply_metadata(self, entry: FileEntry, metadata: dict) -> None:
        if not metadata:
            return
        if "size" in metadata:
            try:
                entry.size = int(float(metadata["size"]))
            except (TypeError, ValueError):
                pass
        if metadata.get("estimated_time") is not None:
            try:
                entry.estimated_time = float(metadata["estimated_time"])
            except (TypeError, ValueError):
                pass
        if metadata.get("layer_count") is not None:
            try:
                entry.layer_count = int(float(metadata["layer_count"]))
            except (TypeError, ValueError):
                pass
        if metadata.get("layer_height") is not None:
            try:
                entry.layer_height = float(metadata["layer_height"])
            except (TypeError, ValueError):
                pass
        entry.filament_type = str(metadata.get("filament_type") or entry.filament_type)
        entry.slicer = str(metadata.get("slicer") or entry.slicer)
        thumbnails = metadata.get("thumbnails")
        candidates = []
        if isinstance(thumbnails, list):
            candidates = [
                item
                for item in thumbnails
                if isinstance(item, dict)
                and isinstance(item.get("relative_path"), str)
                and item.get("relative_path")
            ]
        if candidates:
            chosen = min(
                candidates,
                key=lambda item: abs(int(item.get("width") or 0) - 64),
            )
            entry.thumbnail_path = str(chosen.get("relative_path") or "")
            chosen_large = min(
                candidates,
                key=lambda item: abs(int(item.get("width") or 0) - 160),
            )
            entry.large_thumbnail_path = str(chosen_large.get("relative_path") or "")
        parent = entry.path.rsplit("/", 1)[0] if "/" in entry.path else ""

        def asset_path(relative: str, fallback: str) -> str:
            value = relative.lstrip("/")
            if not value:
                value = fallback
            if parent and not (value == parent or value.startswith(f"{parent}/")):
                value = f"{parent}/{value}"
            return value

        entry.thumbnail_path = asset_path(entry.thumbnail_path, f".thumbs/{entry.stem}-64x64.png")
        entry.large_thumbnail_path = asset_path(
            entry.large_thumbnail_path,
            f".thumbs/{entry.stem}-160x160.png",
        )

    def _gcode_entries(self, raw_files: list) -> List[FileEntry]:
        entries: List[FileEntry] = []
        for item in raw_files:
            if not isinstance(item, dict):
                continue
            path = str(item.get("path") or "")
            if (
                not path.lower().endswith(".gcode")
                or any(part.startswith(".") for part in path.split("/"))
                or bool(item.get("is_directory"))
            ):
                continue
            entries.append(self._file_entry(item))
        return entries

    async def _load_files(self, force: bool = False) -> None:
        if self.loaded_files and not force:
            return
        entries = self._gcode_entries(await self.moonraker.fetch_gcode_files())
        entries = [entry for entry in entries if not is_usb_path(entry.path)]
        entries.sort(key=lambda item: (item.modified, item.path), reverse=True)
        self.files = entries
        self.loaded_files = True

    async def _usb_files(
        self,
        relative: str,
        depth: int = 0,
        usages: Optional[List[dict]] = None,
    ) -> List[dict]:
        if depth > 6:
            return []
        try:
            directory = await self.moonraker.fetch_directory(f"gcodes/{relative}")
        except Exception as exc:
            log.debug("files: USB folder unavailable %s: %s", relative, exc)
            return []
        if depth == 0 and usages is not None:
            usage = directory.get("disk_usage")
            if isinstance(usage, dict):
                usages.append(usage)
        files: List[dict] = []
        for item in directory.get("files") or []:
            if not isinstance(item, dict):
                continue
            filename = str(item.get("filename") or "")
            if not filename or filename.startswith(".") or not filename.lower().endswith(".gcode"):
                continue
            files.append({**item, "path": f"{relative}/{filename}"})
        for item in directory.get("dirs") or []:
            if not isinstance(item, dict):
                continue
            dirname = str(item.get("dirname") or "")
            if not dirname or dirname.startswith("."):
                continue
            files.extend(await self._usb_files(f"{relative}/{dirname}", depth + 1, usages))
        return files

    async def _load_usb(self, force: bool = False) -> None:
        if self.loaded_usb and not force:
            return
        root = await self.moonraker.fetch_directory("gcodes")
        mounts = sorted(
            str(item.get("dirname") or "")
            for item in root.get("dirs") or []
            if isinstance(item, dict) and is_usb_path(str(item.get("dirname") or ""))
        )
        self.usb_mounted = bool(mounts)
        raw_files: List[dict] = []
        usages: List[dict] = []
        for mount in mounts:
            raw_files.extend(await self._usb_files(mount, usages=usages))
        self._apply_usb_usage(usages)
        entries = self._gcode_entries(raw_files)
        entries.sort(key=lambda item: (item.modified, item.path), reverse=True)
        self.usb = entries
        self.loaded_usb = True

    async def _load_recent(self, force: bool = False) -> None:
        if self.loaded_recent and not force:
            return
        jobs = await self.moonraker.fetch_history(limit=_RECENT_FETCH)
        entries: List[FileEntry] = []
        seen = set()
        for job in jobs:
            if not isinstance(job, dict):
                continue
            filename = str(job.get("filename") or "")
            if not filename or filename in seen or job.get("exists") is False:
                continue
            seen.add(filename)
            entries.append(self._recent_entry(job))
            if len(entries) >= _RECENT_LIMIT:
                break
        self.recent = entries
        self.loaded_recent = True

    async def _load_thumbnail(self, entry: FileEntry) -> None:
        if entry.thumb_loaded:
            return
        entry.thumb_loaded = True
        if not entry.thumbnail_path:
            return
        try:
            data = await self.moonraker.fetch_gcode_asset(entry.thumbnail_path)
        except Exception as exc:
            log.debug("files: thumbnail unavailable %s: %s", entry.thumbnail_path, exc)
            return
        entry.thumbnail = decode_png_rgba(data)

    async def _enrich(self, entry: FileEntry) -> None:
        if not entry.enriched:
            entry.enriched = True
            try:
                metadata = await self.moonraker.fetch_file_metadata(entry.path)
            except Exception as exc:
                log.debug("files: metadata unavailable %s: %s", entry.path, exc)
                metadata = {}
            if isinstance(metadata, dict) and metadata:
                self._apply_metadata(entry, metadata)
            elif is_usb_path(entry.path):
                entry.needs_metadata_scan = True
        await self._load_thumbnail(entry)

    async def scan_entry_metadata(self, entry: FileEntry) -> bool:
        if not entry.needs_metadata_scan:
            return False
        entry.needs_metadata_scan = False
        try:
            metadata = await self.moonraker.scan_file_metadata(entry.path)
            if not metadata:
                metadata = await self.moonraker.fetch_file_metadata(entry.path)
        except Exception as exc:
            log.debug("files: metadata scan unavailable %s: %s", entry.path, exc)
            return False
        if not isinstance(metadata, dict) or not metadata:
            return False
        self._apply_metadata(entry, metadata)
        had_large = entry.large_thumb_loaded
        entry.thumb_loaded = False
        entry.thumbnail = None
        entry.large_thumb_loaded = False
        entry.large_thumbnail = None
        await self._load_thumbnail(entry)
        if had_large:
            await self.load_large_thumbnail(entry)
        return True

    async def load_large_thumbnail(self, entry: FileEntry) -> None:
        if entry.large_thumb_loaded:
            return
        entry.large_thumb_loaded = True
        if entry.large_thumbnail_path:
            try:
                data = await self.moonraker.fetch_gcode_asset(entry.large_thumbnail_path)
                entry.large_thumbnail = decode_png_rgba(data)
            except Exception as exc:
                log.debug(
                    "files: large thumbnail unavailable %s: %s",
                    entry.large_thumbnail_path,
                    exc,
                )
        self.revision += 1

    async def load_print_thumbnail(
        self, filename: str
    ) -> Tuple[Optional[Thumbnail], Dict[str, Any]]:
        if not filename:
            return None, {}
        entry = FileEntry(path=filename)
        try:
            metadata = await self.moonraker.fetch_file_metadata(filename)
        except Exception as exc:
            log.debug("files: print metadata unavailable %s: %s", filename, exc)
            metadata = {}
        self._apply_metadata(
            entry,
            metadata if isinstance(metadata, dict) and metadata else {"slicer": ""},
        )
        await self._load_thumbnail(entry)
        await self.load_large_thumbnail(entry)
        return (
            entry.large_thumbnail or entry.thumbnail,
            metadata if isinstance(metadata, dict) else {},
        )

    async def load_print_footprint(
        self, filename: str
    ) -> Optional[Tuple[float, float, float, float]]:
        if not filename:
            return None
        try:
            data = await self.moonraker.fetch_gcode_prefix(filename)
        except Exception as exc:
            log.debug("files: print footprint unavailable %s: %s", filename, exc)
            return None
        return parse_gcode_footprint(data)

    def _apply_usb_usage(self, usages: List[dict]) -> None:
        frees: List[int] = []
        totals: List[int] = []
        for usage in usages:
            try:
                if "free" in usage:
                    frees.append(int(usage["free"]))
                if "total" in usage:
                    totals.append(int(usage["total"]))
            except (TypeError, ValueError):
                continue
        self.usb_disk_free = sum(frees) if frees else None
        self.usb_disk_total = sum(totals) if totals else None

    async def _load_disk_usage(self) -> None:
        try:
            usage = await self.moonraker.fetch_disk_usage()
        except Exception as exc:
            log.debug("files: disk usage unavailable: %s", exc)
            return
        if not isinstance(usage, dict):
            return
        if "free" in usage:
            try:
                self.disk_free = int(usage["free"])
            except (TypeError, ValueError):
                pass
        if "total" in usage:
            try:
                self.disk_total = int(usage["total"])
            except (TypeError, ValueError):
                pass

    async def delete_entry(self, entry: FileEntry) -> None:
        await self.moonraker.delete_gcode_file(entry.path)
        self.files = [item for item in self.files if item.path != entry.path]
        self.recent = [item for item in self.recent if item.path != entry.path]
        self.usb = [item for item in self.usb if item.path != entry.path]
        await self._load_disk_usage()
        self.revision += 1

    async def copy_entry_to_printer(self, entry: FileEntry) -> str:
        source = entry.path.lstrip("/")
        parts = source.split("/")
        if not source or not is_usb_path(source) or any(part in ("", ".", "..") for part in parts):
            raise ValueError("Invalid USB file path")
        destination = parts[-1]
        await self.moonraker.copy_gcode_file(source, destination)
        self.loaded_files = False
        self.loaded_recent = False
        await self._load_disk_usage()
        self.revision += 1
        return destination

    async def load_page(self, tab: int, page: int, per_page: int = _FILES_PER_PAGE) -> None:
        self.loading = True
        self.error = ""
        try:
            if tab == 0:
                await asyncio.gather(self._load_files(), self._load_disk_usage())
            elif tab == 2:
                await asyncio.gather(self._load_usb(), self._load_disk_usage())
            else:
                await asyncio.gather(self._load_recent(), self._load_disk_usage())
            entries = self.page_entries(tab, page, per_page)
            await asyncio.gather(*(self._enrich(entry) for entry in entries))
        except Exception as exc:
            self.error = str(exc) or exc.__class__.__name__
            log.warning("files: load failed: %s", self.error)
        finally:
            self.loading = False
            self.revision += 1
