"""Shared cached 3D coordinate cube visualization for Move pages."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from ...file_browser import Thumbnail, thumbnail_rects
from ...ui.draw import fill, text_font

Point = Tuple[int, int]


@dataclass(frozen=True)
class CubeStyle:
    background: int
    border: int
    back: int
    floor: int
    side: int
    top: int
    edge: int
    front_edge: int
    guide: int
    marker: int
    inner: int
    grid: int = 0
    grid_divisions: int = 5
    grid_labels: bool = True
    grid_label: int = 0
    grid_local: bool = False
    fit_floor: bool = False
    projection: str = "front"
    padding: int = 10
    marker_radius: int = 4


_PROJECTIONS = {
    "front": (
        (0.150, 0.0),
        (0.030, -0.066),
        (0.0, -0.140),
    ),
    "orca": (
        (0.7071, -0.5),
        (-0.7071, -0.5),
        (0.0, -0.7071),
    ),
}
_CUBE_MAX = 500.0
_SCENE_EPSILON = 1e-4
_ORCA_ZOOM_MARGIN = 1.025
_CORNERS = (
    (0, 0, 0),
    (1, 0, 0),
    (1, 1, 0),
    (0, 1, 0),
    (0, 0, 1),
    (1, 0, 1),
    (1, 1, 1),
    (0, 1, 1),
)
_EDGES = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 0),
    (4, 5),
    (5, 6),
    (6, 7),
    (7, 4),
    (0, 4),
    (1, 5),
    (2, 6),
    (3, 7),
)
_FRONT_EDGES = ((0, 1), (1, 5), (5, 4), (4, 0))
_BACK_FACE = ((3, 2, 6, 7), "back")
_FLOOR_FACE = ((0, 1, 2, 3), "floor")
_SIDE_FACE = ((1, 2, 6, 5), "side")
_TOP_FACE = ((4, 5, 6, 7), "top")


def _raw_point(
    x: float,
    y: float,
    z: float,
    basis: Tuple[Tuple[float, float], Tuple[float, float], Tuple[float, float]],
) -> Tuple[float, float]:
    bx, by, bz = basis
    return (
        x * bx[0] + y * by[0] + z * bz[0],
        x * bx[1] + y * by[1] + z * bz[1],
    )


def _buf_quad(
    buf: List[List[int]],
    origin: Point,
    points: Tuple[Point, ...],
    color: int,
) -> None:
    ox, oy = origin
    bw, bh = len(buf[0]), len(buf)
    min_y = min(point[1] for point in points)
    max_y = max(point[1] for point in points)
    for y in range(min_y, max_y + 1):
        yf = y + 0.5
        xs = []
        for index, point in enumerate(points):
            nxt = points[(index + 1) % len(points)]
            y1, y2 = point[1], nxt[1]
            if (y1 <= yf < y2) or (y2 <= yf < y1):
                xs.append(point[0] + (nxt[0] - point[0]) * (yf - y1) / (y2 - y1))
        if len(xs) < 2:
            continue
        xs.sort()
        left = max(0, int(round(xs[0])) - ox)
        right = min(bw - 1, int(round(xs[-1])) - ox)
        ry = y - oy
        if 0 <= ry < bh and right >= left:
            row = buf[ry]
            for x in range(left, right + 1):
                row[x] = color


def _buf_line(
    buf: List[List[int]],
    origin: Point,
    start: Point,
    end: Point,
    color: int,
) -> None:
    ox, oy = origin
    bw, bh = len(buf[0]), len(buf)
    x1, y1 = start
    x2, y2 = end
    dx = abs(x2 - x1)
    dy = -abs(y2 - y1)
    sx = 1 if x1 < x2 else -1
    sy = 1 if y1 < y2 else -1
    err = dx + dy
    while True:
        x, y = x1 - ox, y1 - oy
        if 0 <= x < bw and 0 <= y < bh:
            buf[y][x] = color
        if x1 == x2 and y1 == y2:
            break
        err2 = 2 * err
        if err2 >= dy:
            err += dy
            x1 += sx
        if err2 <= dx:
            err += dx
            y1 += sy


def _nice_step(span: float) -> float:
    raw = max(1e-6, span / 4.0)
    exp = math.floor(math.log10(raw))
    base = 10.0**exp
    best = base
    best_dist = abs(math.log(max(1e-9, raw / best)))
    for mult in (2.0, 5.0, 10.0):
        candidate = mult * base
        dist = abs(math.log(max(1e-9, raw / candidate)))
        if dist < best_dist:
            best = candidate
            best_dist = dist
    return best


def _axis_ticks(low: float, high: float, unit: float) -> List[Tuple[float, float]]:
    if high <= low:
        return []
    step = _nice_step(high - low)
    first = math.ceil(low / step - 1e-9) * step
    ticks: List[Tuple[float, float]] = []
    value = first
    while value <= high + step * 1e-9:
        ticks.append(((value - low) * unit, value))
        value += step
    return ticks


def _format_tick(value: float, high: float, low: float) -> str:
    span = high - low
    if span < 10:
        return f"{value:.1f}".rstrip("0").rstrip(".")
    return f"{int(round(value))}"


def _outline(panel, x: int, y: int, w: int, h: int, color: int) -> None:
    fill(panel, x, y, w, 1, color)
    fill(panel, x, y + h - 1, w, 1, color)
    fill(panel, x, y, 1, h, color)
    fill(panel, x + w - 1, y, 1, h, color)


def _thumbnail_content_bounds(thumb: Thumbnail) -> Tuple[int, int, int, int]:
    left, top = thumb.width, thumb.height
    right = bottom = -1
    for y, row in enumerate(thumb.rows):
        for x in range(thumb.width):
            if row[x * 4 + 3] > 8:
                if x < left:
                    left = x
                if x > right:
                    right = x
                if y < top:
                    top = y
                if y > bottom:
                    bottom = y
    if right < left or bottom < top:
        return 0, 0, thumb.width, thumb.height
    return left, top, right + 1, bottom + 1


def _crop_thumbnail(thumb: Thumbnail, box: Tuple[int, int, int, int]) -> Thumbnail:
    left, top, right, bottom = box
    rows = [row[left * 4 : right * 4] for row in thumb.rows[top:bottom]]
    return Thumbnail(right - left, bottom - top, rows)


class CoordinateCube:
    def __init__(self, panel, rect: Tuple[int, int, int, int], style: CubeStyle) -> None:
        self.panel = panel
        self.rect = rect
        self.style = style
        self._basis = _PROJECTIONS.get(style.projection, _PROJECTIONS["front"])
        self._bounds: Tuple[float, float, float, float, float] = (
            0.0,
            _CUBE_MAX,
            0.0,
            _CUBE_MAX,
            _CUBE_MAX,
        )
        self._unit = 1.0
        self._ext_x = _CUBE_MAX
        self._ext_y = _CUBE_MAX
        self._ext_z = _CUBE_MAX
        self._scale = 1.0
        self._origin = (float(rect[0]), float(rect[1]))
        self._points: Dict[int, Point] = {}
        self._x_ticks: List[Tuple[float, float]] = []
        self._y_ticks: List[Tuple[float, float]] = []
        self._buffer: Optional[List[List[int]]] = None
        self._marker_pixels: set[Point] = set()
        self._last_marker: Optional[Tuple[float, float, float, bool]] = None
        self._label_rects: List[Tuple[int, int, int, int]] = []
        self._layout(self._bounds)

    def _layout(self, bounds: Tuple[float, float, float, float, float]) -> None:
        rect = self.rect
        style = self.style
        xmin, xmax, ymin, ymax, zmax = bounds
        span_x = max(1e-6, xmax - xmin)
        span_y = max(1e-6, ymax - ymin)
        span_z = max(1e-6, zmax)
        unit = _CUBE_MAX / max(span_x, span_y, span_z)
        ext_x = span_x * unit
        ext_y = span_y * unit
        ext_z = span_z * unit
        raw = {
            index: _raw_point(
                ext_x * corner[0],
                ext_y * corner[1],
                ext_z * corner[2],
                self._basis,
            )
            for index, corner in enumerate(_CORNERS)
        }
        fit_points = [raw[index] for index in range(4)] if style.fit_floor else list(raw.values())
        min_u = min(point[0] for point in fit_points)
        max_u = max(point[0] for point in fit_points)
        min_v = min(point[1] for point in fit_points)
        max_v = max(point[1] for point in fit_points)
        pad = style.padding
        if style.fit_floor:
            left = right = top = bottom = pad
        elif style.grid and style.grid_labels and style.grid_divisions > 1:
            left, right, top, bottom = 25, 26, 10, 14
        else:
            left = right = top = bottom = pad
        avail_w = max(1, rect[2] - left - right)
        avail_h = max(1, rect[3] - top - bottom)
        scale = min(avail_w / max(1e-6, max_u - min_u), avail_h / max(1e-6, max_v - min_v))
        scaled_w = (max_u - min_u) * scale
        scaled_h = (max_v - min_v) * scale
        off_x = rect[0] + left + (avail_w - scaled_w) / 2.0
        off_y = rect[1] + top + (avail_h - scaled_h) / 2.0
        origin = (off_x - min_u * scale, off_y - min_v * scale)
        self._unit = unit
        self._ext_x = ext_x
        self._ext_y = ext_y
        self._ext_z = ext_z
        self._scale = scale
        self._origin = origin
        self._points = {index: self._screen(point[0], point[1]) for index, point in raw.items()}

    def _screen(self, raw_u: float, raw_v: float) -> Point:
        return (
            int(round(self._origin[0] + raw_u * self._scale)),
            int(round(self._origin[1] + raw_v * self._scale)),
        )

    def _project(self, x: float, y: float, z: float) -> Point:
        raw_u, raw_v = _raw_point(x, y, z, self._basis)
        return self._screen(raw_u, raw_v)

    def _project_world(self, x: float, y: float, z: float) -> Point:
        xmin, _xmax, ymin, _ymax, _zmax = self._bounds
        return self._project(
            (x - xmin) * self._unit,
            (y - ymin) * self._unit,
            z * self._unit,
        )

    def reset(self) -> None:
        self._buffer = None
        self._marker_pixels = set()
        self._last_marker = None
        self._label_rects = []

    def _is_full_bed(self) -> bool:
        xmin, xmax, ymin, ymax, _zmax = self._bounds
        return (
            abs(xmin) < 1.0
            and abs(ymin) < 1.0
            and abs(xmax - _CUBE_MAX) < 1.0
            and abs(ymax - _CUBE_MAX) < 1.0
        )

    def _draw_front_arrow(self, buffer: List[List[int]], origin: Point) -> None:
        start = self._project(self._ext_x * 0.32, 0.0, 0.0)
        direction = (-self._basis[1][0], -self._basis[1][1])
        length = math.hypot(direction[0], direction[1]) or 1.0
        ux, uy = direction[0] / length, direction[1] / length
        tip = (
            int(round(start[0] + ux * 9.0)),
            int(round(start[1] + uy * 9.0)),
        )
        base = (
            int(round(tip[0] - ux * 4.0)),
            int(round(tip[1] - uy * 4.0)),
        )
        px, py = -uy, ux
        head_a = (
            int(round(base[0] + px * 3.0)),
            int(round(base[1] + py * 3.0)),
        )
        head_b = (
            int(round(base[0] - px * 3.0)),
            int(round(base[1] - py * 3.0)),
        )
        color = self.style.marker
        _buf_line(buffer, origin, start, tip, color)
        _buf_line(buffer, origin, tip, head_a, color)
        _buf_line(buffer, origin, tip, head_b, color)

    def _draw_plate(self, buffer: List[List[int]], origin: Point) -> None:
        style = self.style
        border = style.front_edge or style.edge
        corners = (
            self._project(0.0, 0.0, 0.0),
            self._project(self._ext_x, 0.0, 0.0),
            self._project(self._ext_x, self._ext_y, 0.0),
            self._project(0.0, self._ext_y, 0.0),
        )
        full = self._is_full_bed()
        if full:
            x0 = self._ext_x * 0.15
            x1 = self._ext_x * 0.85
            y0 = -20.0 * self._unit
            tab = (
                self._project(x0, 0.0, 0.0),
                self._project(x1, 0.0, 0.0),
                self._project(x1, y0, 0.0),
                self._project(x0, y0, 0.0),
            )
            _buf_quad(buffer, origin, tab, style.floor)
            for index in range(4):
                _buf_line(buffer, origin, tab[index], tab[(index + 1) % 4], border)
        for index in range(4):
            _buf_line(buffer, origin, corners[index], corners[(index + 1) % 4], border)

    def _thumbnail_placement(
        self, thumb: Thumbnail, object_bounds: Optional[Tuple[float, float, float, float, float]]
    ) -> Tuple[Thumbnail, int, int, int, int]:
        if object_bounds is not None:
            ox0, ox1, oy0, oy1, oh = object_bounds
            if ox1 > ox0 and oy1 > oy0 and oh > 0:
                width = ox1 - ox0
                depth = oy1 - oy0
                bx0, bx1 = ox0 - 0.01 * width, ox1 + 0.01 * width
                by0, by1 = oy0 - 0.01 * depth, oy1 + 0.01 * depth
                bz0, bz1 = -_SCENE_EPSILON, oh
                height = bz1 - bz0
                bz0 -= 0.02 * height
                bz1 += 0.02 * height
                raw = [
                    _raw_point(x, y, z, self._basis)
                    for x in (bx0, bx1)
                    for y in (by0, by1)
                    for z in (bz0, bz1)
                ]
                du = max(p[0] for p in raw) - min(p[0] for p in raw)
                dv = max(p[1] for p in raw) - min(p[1] for p in raw)
                zoom = 0.0
                if du > 0 and dv > 0:
                    zoom = min(
                        thumb.width / (du * _ORCA_ZOOM_MARGIN),
                        thumb.height / (dv * _ORCA_ZOOM_MARGIN),
                    )
                ours = self._unit * self._scale
                if zoom > 0 and ours > 0:
                    ratio = ours / zoom
                    tw = max(1, int(round(thumb.width * ratio)))
                    th = max(1, int(round(thumb.height * ratio)))
                    cx = (bx0 + bx1) / 2.0
                    cy = (by0 + by1) / 2.0
                    cz = (bz0 + bz1) / 2.0
                    px, py = self._project_world(cx, cy, cz)
                    return (
                        thumb,
                        tw,
                        th,
                        int(round(px - tw / 2.0)),
                        int(round(py - th / 2.0)),
                    )
        bx, by, bw, bh = self.rect
        image = _crop_thumbnail(thumb, _thumbnail_content_bounds(thumb))
        pad = 2
        fit = min(
            (bw - 2 * pad) / max(1, image.width),
            (bh - 2 * pad) / max(1, image.height),
        )
        tw = max(1, int(round(image.width * fit)))
        th = max(1, int(round(image.height * fit)))
        return image, tw, th, bx + (bw - tw) // 2, by + (bh - th) // 2

    def draw_static(
        self,
        thumbnail: Optional[Thumbnail] = None,
        bounds: Optional[Tuple[float, float, float, float, float]] = None,
        object_bounds: Optional[Tuple[float, float, float, float, float]] = None,
    ) -> None:
        bx, by, bw, bh = self.rect
        style = self.style
        if bounds is not None and bounds[1] > bounds[0] and bounds[3] > bounds[2] and bounds[4] > 0:
            self._bounds = bounds
        else:
            self._bounds = (0.0, _CUBE_MAX, 0.0, _CUBE_MAX, _CUBE_MAX)
        self._layout(self._bounds)
        buffer = [[style.background for _ in range(bw)] for _ in range(bh)]
        if thumbnail is None:
            faces = (
                (_BACK_FACE, style.back),
                (_FLOOR_FACE, style.floor),
                (_SIDE_FACE, style.side),
                (_TOP_FACE, style.top),
            )
            for (indices, _name), color in faces:
                _buf_quad(
                    buffer,
                    (bx, by),
                    tuple(self._points[index] for index in indices),
                    color,
                )
        xmin, xmax, ymin, ymax, _zmax = self._bounds
        self._x_ticks = _axis_ticks(xmin, xmax, self._unit)
        self._y_ticks = _axis_ticks(ymin, ymax, self._unit)
        if thumbnail is not None:
            self._draw_plate(buffer, (bx, by))
        if style.grid and style.grid_divisions > 1:
            for norm, _value in self._x_ticks:
                if 0.0 < norm < self._ext_x:
                    _buf_line(
                        buffer,
                        (bx, by),
                        self._project(norm, 0.0, 0.0),
                        self._project(norm, self._ext_y, 0.0),
                        style.grid,
                    )
            for norm, _value in self._y_ticks:
                if 0.0 < norm < self._ext_y:
                    _buf_line(
                        buffer,
                        (bx, by),
                        self._project(0.0, norm, 0.0),
                        self._project(self._ext_x, norm, 0.0),
                        style.grid,
                    )
        if thumbnail is None:
            for start, end in _EDGES:
                _buf_line(
                    buffer,
                    (bx, by),
                    self._points[start],
                    self._points[end],
                    style.edge,
                )
            for start, end in _FRONT_EDGES:
                _buf_line(
                    buffer,
                    (bx, by),
                    self._points[start],
                    self._points[end],
                    style.front_edge,
                )
        else:
            image, tw, th, offx, offy = self._thumbnail_placement(thumbnail, object_bounds)
            for rx, ry, rw, rh, color in thumbnail_rects(image, style.background, tw, th):
                x0 = max(0, rx)
                x1 = min(tw, rx + rw)
                y0 = max(0, ry)
                y1 = min(th, ry + rh)
                for yy in range(y0, y1):
                    buffer_y = offy - by + yy
                    if not 0 <= buffer_y < bh:
                        continue
                    row = buffer[buffer_y]
                    for xx in range(x0, x1):
                        buffer_x = offx - bx + xx
                        if 0 <= buffer_x < bw:
                            row[buffer_x] = color
            if not self._is_full_bed():
                self._draw_front_arrow(buffer, (bx, by))
        for yy in range(bh):
            row = buffer[yy]
            x = 0
            while x < bw:
                color = row[x]
                start_x = x
                x += 1
                while x < bw and row[x] == color:
                    x += 1
                fill(self.panel, bx + start_x, by + yy, x - start_x, 1, color)
        _outline(self.panel, bx, by, bw, bh, style.border)
        self._buffer = buffer
        self._marker_pixels = set()
        self._last_marker = None
        self._draw_labels()

    def _draw_labels(self) -> None:
        style = self.style
        self._label_rects = []
        if not (style.grid and style.grid_labels and style.grid_divisions > 1):
            return
        color = style.grid_label or style.guide
        xmin, xmax, ymin, ymax, zmax = self._bounds
        if style.grid_local:
            x_lo: Optional[str] = None
            y_lo: Optional[str] = None
            z_lo: Optional[str] = None
            x_hi: Optional[str] = _format_tick(xmax - xmin, xmax - xmin, 0.0)
            y_hi: Optional[str] = _format_tick(ymax - ymin, ymax - ymin, 0.0)
            z_hi: Optional[str] = _format_tick(zmax, zmax, 0.0)
        else:
            x_lo = _format_tick(xmin, xmax, xmin)
            x_hi = _format_tick(xmax, xmax, xmin)
            y_lo = _format_tick(ymin, ymax, ymin)
            y_hi = _format_tick(ymax, ymax, ymin)
            z_lo = None
            z_hi = _format_tick(zmax, zmax, 0.0)
        items: List[Tuple[str, int, int, int, int, int]] = []
        if style.grid_local:
            bx, by, bw, bh = self.rect
            label_w, label_h = 34, 12
            items.append((str(z_hi), bx + bw - label_w - 2, by + 2, label_w, label_h, 2))
            for norm_x, norm_y, label in (
                (self._ext_x, 0.0, x_hi),
                (0.0, self._ext_y, y_hi),
                (0.0, 0.0, "0,0"),
            ):
                if label is None:
                    continue
                px, py = self._project(norm_x, norm_y, 0.0)
                lx = min(max(px - label_w // 2, bx + 2), bx + bw - label_w - 2)
                ly = min(max(py + 5, by + 2), by + bh - label_h - 2)
                items.append((label, lx, ly, label_w, label_h, 1))
        else:
            for norm_x, xlabel in ((0.0, x_lo), (self._ext_x, x_hi)):
                if xlabel is not None:
                    px, py = self._project(norm_x, 0.0, 0.0)
                    items.append((xlabel, px - 13, py + 1, 26, 12, 1))
            for norm_y, ylabel in ((0.0, y_lo), (self._ext_y, y_hi)):
                if ylabel is not None:
                    px, py = self._project(0.0, norm_y, 0.0)
                    items.append((ylabel, px - 25, py - 11, 24, 12, 2))
            for norm_z, zlabel in ((0.0, z_lo), (self._ext_z, z_hi)):
                if zlabel is None:
                    continue
                if style.projection == "front":
                    px, py = self._project(self._ext_x, self._ext_y, norm_z)
                    items.append((zlabel, px + 2, py - 6, 24, 12, 0))
                else:
                    px, py = self._project(self._ext_x, 0.0, norm_z)
                    items.append((zlabel, px + 2, py - 12, 24, 12, 0))
        rects: List[Tuple[int, int, int, int]] = []
        for label, x, y, w, h, align in items:
            text_font(
                self.panel,
                x,
                y,
                w,
                h,
                label,
                color,
                style.background,
                1,
                align,
                True,
            )
            rects.append((x, y, w, h))
        self._label_rects = rects

    def _erase_marker(self) -> None:
        if not self._marker_pixels or self._buffer is None:
            return
        bx, by, bw, bh = self.rect
        rows: Dict[int, List[int]] = {}
        for x, y in self._marker_pixels:
            if bx <= x < bx + bw and by <= y < by + bh:
                rows.setdefault(y, []).append(x)
        touched_labels = any(
            lx <= px < lx + lw and ly <= py < ly + lh
            for px, py in self._marker_pixels
            for lx, ly, lw, lh in self._label_rects
        )
        for y, xs in rows.items():
            xs.sort()
            start = prev = xs[0]
            color = self._buffer[y - by][start - bx]
            for x in xs[1:]:
                pixel = self._buffer[y - by][x - bx]
                if x == prev + 1 and pixel == color:
                    prev = x
                    continue
                fill(self.panel, start, y, prev - start + 1, 1, color)
                start = prev = x
                color = pixel
            fill(self.panel, start, y, prev - start + 1, 1, color)
        self._marker_pixels = set()
        if touched_labels:
            self._draw_labels()

    def _draw_marker(self, x: float, y: float, z: float) -> None:
        if self._buffer is None:
            self.draw_static()
        bx, by, bw, bh = self.rect
        style = self.style
        xmin, _xmax, ymin, _ymax, _zmax = self._bounds
        nx = max(0.0, min(self._ext_x, (x - xmin) * self._unit))
        ny = max(0.0, min(self._ext_y, (y - ymin) * self._unit))
        nz = max(0.0, min(self._ext_z, z * self._unit))
        px, py = self._project(nx, ny, nz)
        _, base_y = self._project(nx, ny, 0.0)
        pixels = self._marker_pixels
        if py != base_y and bx <= px < bx + bw:
            top, bottom = sorted((base_y, py))
            top = max(top, by)
            bottom = min(bottom, by + bh - 1)
            if bottom >= top:
                fill(self.panel, px, top, 1, bottom - top + 1, style.guide)
                for yy in range(top, bottom + 1):
                    pixels.add((px, yy))
        radius = style.marker_radius
        for r, color in ((radius, style.marker), (max(1, radius - 2), style.inner)):
            for dy in range(-r, r + 1):
                half = int((r * r - dy * dy) ** 0.5)
                yy = py + dy
                if not by <= yy < by + bh:
                    continue
                x0 = max(bx, px - half)
                x1 = min(bx + bw - 1, px + half)
                if x1 < x0:
                    continue
                fill(self.panel, x0, yy, x1 - x0 + 1, 1, color)
                for xx in range(x0, x1 + 1):
                    pixels.add((xx, yy))

    def set_position(self, x: float, y: float, z: float, visible: bool) -> None:
        state = (x, y, z, visible)
        if state == self._last_marker:
            return
        self._last_marker = state
        self._erase_marker()
        if visible:
            self._draw_marker(x, y, z)
