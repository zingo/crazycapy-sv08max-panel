"""Custom canvas main page (dark theme, page-10 replacement)."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, List, Optional, Tuple

from ...compat.sv08max.pages import MainWidget, Page
from ...config import UiConfig
from ...moonraker.state import Heater, PrinterState, clamp_temperature
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.keypad import open_temperature_keypad
from ...screens.placeholders import not_implemented
from ...theme import (
    BED_RANGE,
    CHAMBER_RANGE,
    EXTRUDER_RANGE,
    heat_color,
    rgb565,
    target_color,
)
from ...ui.draw import fill, filled_circle, line, text_font

_BG = rgb565(12, 24, 29)
_PANEL = rgb565(24, 41, 47)
_PANEL_DARK = rgb565(16, 30, 35)
_HEADER = rgb565(52, 96, 110)
_BORDER = rgb565(64, 112, 126)
_TEXT = rgb565(238, 245, 248)
_MUTED = rgb565(146, 175, 185)
_ACCENT = rgb565(80, 205, 230)
_GRID = rgb565(40, 66, 76)
_PLOT_BG = rgb565(9, 18, 22)
_BUTTON_BG = rgb565(36, 75, 86)
_BUTTON_ACTIVE = rgb565(31, 64, 74)
_ICON_MUTED = rgb565(111, 166, 181)
_HEATER_BG = rgb565(14, 28, 33)
_TRACK = rgb565(38, 60, 68)

_NOZZLE_COLOR = rgb565(255, 150, 70)
_BED_COLOR = rgb565(80, 210, 255)
_CHAMBER_COLOR = rgb565(150, 240, 130)

_SCREEN_W = 480
_SCREEN_H = 272
_LEFT_X = 4
_LEFT_W = 52
_FAN_RECT = (408, 6, 68, 36)
_WIFI_RECT = (408, 46, 68, 34)
_LEFT_YS = (8, 72, 136, 200)
_LEFT_H = 58
_HEATERS_X = 62
_HEATERS_Y = 6
_HEATERS_W = 338
_HEATERS_H = 74
_GRAPH_X = 62
_GRAPH_Y = 86
_GRAPH_W = 414
_GRAPH_H = 180
_HEADER_H = 24
_BOX_XS = (67, 178, 289)
_BOX_Y = 31
_BOX_W = 106
_BOX_H = 46
_PLOT_X = 98
_PLOT_Y = 122
_PLOT_W = 370
_PLOT_H = 122
_GX = _PLOT_X + 1
_GY = _PLOT_Y + 1
_GW = _PLOT_W - 2
_GH = _PLOT_H - 2
_GRAPH_MAX = 300.0
_SAMPLE_INTERVAL = 0.9
_MINUTE_SECONDS = 60.0
_WINDOW_SECONDS = 30 * 60.0
_HISTORY_GAP_W = max(1, int(round(_GW / 30.0)))
_HISTORY_LEFT_W = _GW - _HISTORY_GAP_W
_HISTORY_GAP_X = _GX + _HISTORY_LEFT_W
_HISTORY_REDRAW_POINTS = max(2, _HISTORY_LEFT_W // 2 + 1)


@dataclass(frozen=True)
class _HeaterPanel:
    key: str
    title: str
    heater: str
    range_key: str
    default_range: Tuple[float, float]
    color: int


@dataclass(frozen=True)
class TempControl:
    heater: str
    range_key: str
    label: str


_HEATERS: Tuple[_HeaterPanel, ...] = (
    _HeaterPanel(
        "nozzle", "Nozzle", "extruder", "extruder", EXTRUDER_RANGE, _NOZZLE_COLOR
    ),
    _HeaterPanel("bed", "Bed", "heater_bed", "bed", BED_RANGE, _BED_COLOR),
    _HeaterPanel(
        "chamber",
        "Chamber",
        "chamber_temp",
        "chamber",
        CHAMBER_RANGE,
        _CHAMBER_COLOR,
    ),
)
_PANEL_BY_KEY = {panel.key: panel for panel in _HEATERS}

_TEMP_CONTROLS: Dict[int, TempControl] = {
    MainWidget.NOZZLE_TEMP: TempControl("extruder", "extruder", "Nozzle"),
    MainWidget.BED_TEMP: TempControl("heater_bed", "bed", "Bed"),
    MainWidget.CHAMBER_TEMP: TempControl("chamber_temp", "chamber", "Chamber"),
}
TOUCH_TEMP_CONTROLS: Dict[str, TempControl] = {
    "nozzle": _TEMP_CONTROLS[MainWidget.NOZZLE_TEMP],
    "bed": _TEMP_CONTROLS[MainWidget.BED_TEMP],
    "chamber": _TEMP_CONTROLS[MainWidget.CHAMBER_TEMP],
}

_LEFT_BUTTONS = (
    ("Home", "home", "home"),
    ("Move", "move", "move"),
    ("Files", "files", "files"),
    ("Setup", "settings", "settings"),
)
_HOTSPOTS: List[Tuple[int, int, int, int, str]] = []
_HOTSPOTS.append((*_FAN_RECT, "fan"))
_HOTSPOTS.append((*_WIFI_RECT, "wifi"))
for _index, (_label, _action, _icon) in enumerate(_LEFT_BUTTONS):
    _HOTSPOTS.append((_LEFT_X, _LEFT_YS[_index], _LEFT_W, _LEFT_H, _action))
for _panel, _box_x in zip(_HEATERS, _BOX_XS):
    _HOTSPOTS.append((_box_x, _BOX_Y, _BOX_W, _BOX_H, _panel.key))


class MainScreen:
    page = Page.MAIN

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        ui: UiConfig,
        display_page: int = 1,
    ) -> None:
        self.panel = panel
        self.state = state
        self.ui = ui
        self.display_page = display_page
        self._chrome_drawn = False
        self._text_cache: Dict[str, Tuple[str, int, int]] = {}
        self._bar_cache: Dict[str, Tuple[int, int]] = {}
        self._history: Deque[Tuple[float, float, float, Optional[float]]] = deque()
        self._last_sample = 0.0
        self._minute_base = 0.0
        self._gap_prev: List[Optional[Tuple[int, int]]] = [None, None, None]
        self._drawn_minute_base = 0.0
        self._last_plotted_ts = 0.0
        self._graph_needs_full = True

    def reset(self) -> None:
        self._chrome_drawn = False
        self._text_cache.clear()
        self._bar_cache.clear()
        self._drawn_minute_base = 0.0
        self._last_plotted_ts = 0.0
        self._gap_prev = [None, None, None]
        self._graph_needs_full = True

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        control = _TEMP_CONTROLS.get(widget)
        if control is not None:
            self._open_keypad(control, ctx)
            return True
        if widget == MainWidget.MENU_MAIN:
            ctx.show_page(Page.MAIN)
            return True
        if widget == MainWidget.MENU_TOOLS:
            ctx.show_page(Page.MOVE)
            return True
        if widget == MainWidget.MENU_FILES:
            not_implemented(self.state, "File selection")
            return True
        if widget == MainWidget.MENU_SETTINGS:
            ctx.show_page(Page.SYSTEM)
            return True
        if widget == MainWidget.LED:
            ctx.show_page(Page.FAN_LED)
            return True
        if widget == MainWidget.WIFI:
            ctx.show_page(Page.WIFI_DIALOG)
            return True
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        control = _TEMP_CONTROLS.get(widget)
        if control is None:
            return False
        self._set_target(control, value, ctx)
        return True

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.pressed or not event.valid():
            return False
        for left, top, width, height, action in _HOTSPOTS:
            if left <= event.x < left + width and top <= event.y < top + height:
                self._activate(action, ctx)
                return True
        return False

    def animate(self, now: float) -> None:
        pass

    def update(self) -> None:
        if not self._chrome_drawn:
            self.panel.send(visibility("t0", 0))
            self._draw_chrome()
            self._chrome_drawn = True
            self._text_cache.clear()
            self._bar_cache.clear()
        self._sync_heaters()
        self._sync_graph()

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        control = TOUCH_TEMP_CONTROLS.get(action)
        if control is not None:
            self._open_keypad(control, ctx)
            return
        if action == "home":
            ctx.show_page(Page.MAIN)
        elif action == "move":
            ctx.show_page(Page.MOVE)
        elif action == "files":
            not_implemented(self.state, "File selection")
        elif action == "settings":
            ctx.show_page(Page.SYSTEM)
        elif action == "wifi":
            ctx.show_page(Page.WIFI_DIALOG)
        elif action == "fan":
            ctx.show_page(Page.FAN_LED)

    def _open_keypad(self, control: TempControl, ctx: ScreenContext) -> None:
        open_temperature_keypad(
            self.panel,
            self.state,
            ctx,
            control.heater,
            control.range_key,
            control.label,
        )

    def _set_target(
        self, control: TempControl, value: int, ctx: ScreenContext
    ) -> None:
        value = clamp_temperature(
            max(0, value), self.state.temp_ranges, control.range_key
        )
        ctx.run_gcode(
            f"SET_HEATER_TEMPERATURE HEATER={control.heater} TARGET={value}"
        )
        ctx.show_page(Page.MAIN)

    def _outline(self, x: int, y: int, w: int, h: int, color: int) -> None:
        fill(self.panel, x, y, w, 1, color)
        fill(self.panel, x, y + h - 1, w, 1, color)
        fill(self.panel, x, y, 1, h, color)
        fill(self.panel, x + w - 1, y, 1, h, color)

    def _draw_window(
        self, x: int, y: int, w: int, h: int, title: str
    ) -> None:
        fill(self.panel, x, y, w, h, _PANEL)
        self._outline(x, y, w, h, _BORDER)
        fill(self.panel, x + 1, y + 1, w - 2, _HEADER_H - 1, _HEADER)
        fill(self.panel, x + 1, y + _HEADER_H, w - 2, 1, _BORDER)
        if title:
            text_font(
                self.panel, x + 10, y + 5, w - 20, 14, title, _TEXT, _HEADER, 1
            )

    def _draw_chrome(self) -> None:
        fill(self.panel, 0, 0, _SCREEN_W, _SCREEN_H, _BG)
        self._draw_left_column()
        self._draw_top_buttons()
        self._draw_heaters_window()
        self._draw_thermal_window()

    def _draw_top_buttons(self) -> None:
        fx, fy, fw, fh = _FAN_RECT
        fill(self.panel, fx, fy, fw, fh, _BUTTON_BG)
        self._outline(fx, fy, fw, fh, _BORDER)
        text_font(
            self.panel, fx + 2, fy + 3, fw - 4, 14, "FAN/", _ACCENT, _BUTTON_BG, 1, 1
        )
        text_font(
            self.panel, fx + 2, fy + 17, fw - 4, 14, "LIGHT", _ACCENT, _BUTTON_BG, 1, 1
        )
        wx, wy, ww, wh = _WIFI_RECT
        fill(self.panel, wx, wy, ww, wh, _BUTTON_BG)
        self._outline(wx, wy, ww, wh, _BORDER)
        text_font(
            self.panel,
            wx + 2,
            wy + (wh - 14) // 2,
            ww - 4,
            14,
            "WIFI",
            _ACCENT,
            _BUTTON_BG,
            1,
            1,
        )

    def _draw_left_column(self) -> None:
        for index, (_label, action, icon) in enumerate(_LEFT_BUTTONS):
            x = _LEFT_X
            y = _LEFT_YS[index]
            active = action == "home"
            bg = _BUTTON_ACTIVE if active else _PANEL
            border = _ACCENT if active else _BORDER
            fill(self.panel, x, y, _LEFT_W, _LEFT_H, bg)
            self._outline(x, y, _LEFT_W, _LEFT_H, border)
            if active:
                fill(self.panel, x + 1, y + 1, 3, _LEFT_H - 2, _ACCENT)
            icon_color = _ACCENT if active else _ICON_MUTED
            self._draw_icon(icon, x + _LEFT_W // 2, y + 7, icon_color, bg)
            text_font(
                self.panel,
                x + 1,
                y + 36,
                _LEFT_W - 2,
                14,
                _label,
                _TEXT if active else _MUTED,
                bg,
                1,
                1,
            )

    def _draw_icon(self, icon: str, cx: int, y: int, color: int, bg: int) -> None:
        if icon == "home":
            line(self.panel, cx - 12, y + 13, cx, y + 2, color)
            line(self.panel, cx, y + 2, cx + 12, y + 13, color)
            line(self.panel, cx - 11, y + 15, cx, y + 4, color)
            line(self.panel, cx, y + 4, cx + 11, y + 15, color)
            fill(self.panel, cx - 8, y + 13, 16, 13, color)
            fill(self.panel, cx - 2, y + 19, 4, 7, bg)
        elif icon == "move":
            fill(self.panel, cx - 12, y + 13, 24, 3, color)
            fill(self.panel, cx - 1, y + 2, 3, 24, color)
            line(self.panel, cx - 5, y + 7, cx, y + 2, color)
            line(self.panel, cx + 5, y + 7, cx, y + 2, color)
            line(self.panel, cx - 5, y + 20, cx, y + 25, color)
            line(self.panel, cx + 5, y + 20, cx, y + 25, color)
            line(self.panel, cx - 7, y + 9, cx - 12, y + 14, color)
            line(self.panel, cx - 7, y + 19, cx - 12, y + 14, color)
            line(self.panel, cx + 7, y + 9, cx + 12, y + 14, color)
            line(self.panel, cx + 7, y + 19, cx + 12, y + 14, color)
        elif icon == "files":
            fill(self.panel, cx - 12, y + 6, 12, 5, color)
            fill(self.panel, cx - 12, y + 10, 24, 15, color)
            fill(self.panel, cx - 10, y + 12, 20, 11, bg)
        elif icon == "settings":
            for dx, dy in (
                (0, -10),
                (7, -7),
                (10, 0),
                (7, 7),
                (0, 10),
                (-7, 7),
                (-10, 0),
                (-7, -7),
            ):
                fill(self.panel, cx + dx - 2, y + 14 + dy - 2, 4, 4, color)
            filled_circle(self.panel, cx, y + 14, 7, color)
            filled_circle(self.panel, cx, y + 14, 3, bg)

    def _draw_heaters_window(self) -> None:
        self._draw_window(_HEATERS_X, _HEATERS_Y, _HEATERS_W, _HEATERS_H, "")
        for header, box_x in zip(_HEATERS, _BOX_XS):
            fill(self.panel, box_x, _BOX_Y, _BOX_W, _BOX_H, _HEATER_BG)
            self._outline(box_x, _BOX_Y, _BOX_W, _BOX_H, _BORDER)
            text_font(
                self.panel,
                box_x + 4,
                _BOX_Y + 2,
                98,
                14,
                f"{header.title} C",
                header.color,
                _HEATER_BG,
                1,
                0,
            )
            text_font(
                self.panel,
                box_x + 48,
                _BOX_Y + 16,
                8,
                22,
                "/",
                _MUTED,
                _HEATER_BG,
                2,
                1,
            )

    def _draw_thermal_window(self) -> None:
        self._draw_window(_GRAPH_X, _GRAPH_Y, _GRAPH_W, _GRAPH_H, "Thermal")
        self._outline(_PLOT_X, _PLOT_Y, _PLOT_W, _PLOT_H, _BORDER)
        fill(self.panel, _GX, _GY, _GW, _GH, _PLOT_BG)
        for label, y in (("300", 115), ("200", 156), ("100", 195), ("0", 236)):
            text_font(self.panel, 66, y, 28, 14, label, _MUTED, _PANEL, 1, 2)
        legend = (
            (196, "Nozzle", _NOZZLE_COLOR, 70),
            (286, "Bed", _BED_COLOR, 48),
            (354, "Chamber", _CHAMBER_COLOR, 76),
        )
        for x, label, color, width in legend:
            fill(self.panel, x, 97, 12, 3, color)
            text_font(self.panel, x + 16, 91, width, 14, label, color, _HEADER, 1, 0)
        time_labels = (
            (_GX, 0, "-30m"),
            (_GX + _GW // 3 - 22, 1, "-20m"),
            (_GX + 2 * _GW // 3 - 22, 1, "-10m"),
            (_GX + _GW - 44, 2, "now"),
        )
        for x, align, label in time_labels:
            text_font(self.panel, x, 249, 44, 14, label, _MUTED, _PANEL, 1, align)

    def _heater_state(self, key: str) -> Optional[Heater]:
        if key == "nozzle":
            return self.state.extruder
        if key == "bed":
            return self.state.bed
        return self.state.chamber

    def _set_text(
        self,
        key: str,
        x: int,
        y: int,
        w: int,
        h: int,
        value: str,
        color: int,
        bg: int,
        font: int,
        align: int,
    ) -> None:
        cached = self._text_cache.get(key)
        state = (value, color, bg)
        if cached == state:
            return
        text_font(self.panel, x, y, w, h, value, color, bg, font, align)
        self._text_cache[key] = state

    def _set_bar(
        self, key: str, x: int, y: int, w: int, h: int, width: int, color: int
    ) -> None:
        width = max(0, min(w, width))
        cached = self._bar_cache.get(key)
        state = (width, color)
        if cached == state:
            return
        fill(self.panel, x, y, w, h, _TRACK)
        if width:
            fill(self.panel, x, y, width, h, color)
        self._bar_cache[key] = state

    def _sync_heaters(self) -> None:
        self._set_text(
            "heaters:title",
            _HEATERS_X + 10,
            _HEATERS_Y + 5,
            _HEATERS_W - 20,
            14,
            self.state.display_name[:40],
            _TEXT,
            _HEADER,
            1,
            0,
        )
        for header, box_x in zip(_HEATERS, _BOX_XS):
            heater = self._heater_state(header.key)
            temp_range = self.state.temp_ranges.get(
                header.range_key, header.default_range
            )
            if heater is None:
                current_text = "X"
                target_text = "X"
                current_color = _MUTED
                target_pco = _MUTED
                power_width = 0
            else:
                current_text = str(int(round(heater.temperature)))
                target_text = str(int(round(heater.target)))
                current_color = heat_color(heater.temperature, temp_range)
                target_pco = target_color(heater.temperature, heater.target)
                power = max(0.0, min(1.0, heater.power))
                power_width = int(round(98 * power))
            self._set_text(
                f"{header.key}:current",
                box_x + 2,
                _BOX_Y + 16,
                45,
                22,
                current_text,
                current_color,
                _HEATER_BG,
                2,
                2,
            )
            self._set_text(
                f"{header.key}:target",
                box_x + 57,
                _BOX_Y + 16,
                45,
                22,
                target_text,
                target_pco,
                _HEATER_BG,
                2,
                0,
            )
            self._set_bar(
                f"{header.key}:power",
                box_x + 4,
                _BOX_Y + 39,
                98,
                4,
                power_width,
                header.color,
            )

    def _snapshot(self) -> Tuple[float, float, Optional[float]]:
        chamber = (
            self.state.chamber.temperature
            if self.state.chamber is not None
            else None
        )
        return (
            self.state.extruder.temperature,
            self.state.bed.temperature,
            chamber,
        )

    def record_sample(self, now: Optional[float] = None) -> bool:
        if now is None:
            now = time.monotonic()
        snapshot = self._snapshot()
        if self._minute_base <= 0.0:
            self._minute_base = now
        elif now - self._minute_base >= _MINUTE_SECONDS:
            minutes = int((now - self._minute_base) // _MINUTE_SECONDS)
            self._minute_base += minutes * _MINUTE_SECONDS
        if (
            not self._history
            or now - self._history[-1][0] > _WINDOW_SECONDS
        ):
            self._history.clear()
            for index in range(174, -1, -1):
                self._history.append((now - index * 10.0, *snapshot))
        if (
            self._last_sample <= 0.0
            or now - self._last_sample >= _SAMPLE_INTERVAL
        ):
            self._history.append((now, *snapshot))
            self._last_sample = now
            while (
                len(self._history) > 1
                and self._history[0][0] < now - _WINDOW_SECONDS - 30.0
            ):
                self._history.popleft()
            return True
        return False

    def _sync_graph(self) -> None:
        self.record_sample()
        if self._minute_base <= 0.0:
            return
        if self._graph_needs_full or self._drawn_minute_base != self._minute_base:
            self._redraw_history(self._minute_base)
            self._gap_prev = [None, None, None]
            self._drawn_minute_base = self._minute_base
            self._last_plotted_ts = self._minute_base - 1e-9
            self._graph_needs_full = False
        for sample in self._history:
            if sample[0] <= self._last_plotted_ts:
                continue
            self._plot_gap_sample(
                sample[0], (sample[1], sample[2], sample[3])
            )
            self._last_plotted_ts = sample[0]

    def _graph_y(self, value: float) -> int:
        clamped = max(0.0, min(_GRAPH_MAX, value))
        return _GY + (_GH - 1) - int(round(clamped * (_GH - 1) / _GRAPH_MAX))

    def _draw_grid(self) -> None:
        for index in (1, 2):
            y = _GY + int(round((_GH - 1) * index / 3))
            line(self.panel, _GX, y, _GX + _GW - 1, y, _GRID)
        for index in (1, 2):
            x = _GX + int(round((_GW - 1) * index / 3))
            line(self.panel, x, _GY, x, _GY + _GH - 1, _GRID)

    def _draw_series(
        self, points: List[Optional[Tuple[int, int]]], color: int
    ) -> None:
        run_start: Optional[Tuple[int, int]] = None
        last: Optional[Tuple[int, int]] = None
        last_y: Optional[int] = None
        for point in points:
            if point is None:
                run_start = None
                last = None
                last_y = None
                continue
            if run_start is None or last is None or last_y is None:
                run_start = point
                last = point
                last_y = point[1]
                continue
            if point[1] == last_y:
                last = point
                continue
            if last != run_start:
                line(self.panel, run_start[0], run_start[1], last[0], last[1], color)
            line(self.panel, last[0], last[1], point[0], point[1], color)
            run_start = point
            last = point
            last_y = point[1]
        if run_start is not None and last is not None and last != run_start:
            line(self.panel, run_start[0], run_start[1], last[0], last[1], color)

    def _redraw_history(self, base_time: float) -> None:
        fill(self.panel, _GX, _GY, _GW, _GH, _PLOT_BG)
        self._draw_grid()
        samples = list(self._history)
        if not samples:
            return
        start = base_time - 29 * _MINUTE_SECONDS
        span = 29 * _MINUTE_SECONDS
        series: Tuple[List[Optional[Tuple[int, int]]], ...] = ([], [], [])
        sample_index = 0
        for index in range(_HISTORY_REDRAW_POINTS):
            target = start + span * index / (_HISTORY_REDRAW_POINTS - 1)
            while sample_index + 1 < len(samples) and abs(
                samples[sample_index + 1][0] - target
            ) <= abs(samples[sample_index][0] - target):
                sample_index += 1
            sample = samples[sample_index]
            x = _GX + int(
                round(index * (_HISTORY_LEFT_W - 1) / (_HISTORY_REDRAW_POINTS - 1))
            )
            for channel in range(3):
                value = sample[channel + 1]
                if value is None:
                    series[channel].append(None)
                else:
                    series[channel].append((x, self._graph_y(value)))
        for channel, color in enumerate(
            (_NOZZLE_COLOR, _BED_COLOR, _CHAMBER_COLOR)
        ):
            self._draw_series(series[channel], color)

    def _plot_gap_sample(
        self, now: float, snapshot: Tuple[float, float, Optional[float]]
    ) -> None:
        elapsed = max(0.0, min(_MINUTE_SECONDS, now - self._minute_base))
        x = _HISTORY_GAP_X + min(
            _HISTORY_GAP_W - 1,
            int(elapsed * _HISTORY_GAP_W / _MINUTE_SECONDS),
        )
        for channel, color in enumerate(
            (_NOZZLE_COLOR, _BED_COLOR, _CHAMBER_COLOR)
        ):
            value = snapshot[channel]
            if value is None:
                self._gap_prev[channel] = None
                continue
            y = self._graph_y(value)
            previous = self._gap_prev[channel]
            if previous is None:
                fill(self.panel, x, y, 1, 1, color)
            elif previous != (x, y):
                line(self.panel, previous[0], previous[1], x, y, color)
            self._gap_prev[channel] = (x, y)
