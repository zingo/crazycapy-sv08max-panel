"""Custom canvas main page (dark theme, page-10 replacement)."""

from __future__ import annotations

import time
from collections import deque
from typing import Deque, Dict, List, Optional, Tuple

from ...chamber import format_temp
from ...compat.sv08max.pages import MainWidget, Page
from ...config import UiConfig
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.keypad import open_chamber_action
from ...screens.placeholders import not_implemented
from ...screens.press import LongPress
from ...theme import heat_color, target_color
from ...ui.draw import fill, line, text_font
from .common.heaters import (
    HEATERS,
    heater_state,
    open_heater_keypad,
    set_heater_target,
)
from .common.nav import (
    draw_nav_button,
    draw_sidebar,
    nav_hotspots,
    nav_index,
)
from .common.style import (
    ACCENT,
    BED_COLOR,
    BG,
    BORDER,
    BUTTON_BG,
    CHAMBER_COLOR,
    GRID,
    HEADER,
    HEATER_BG,
    MUTED,
    NOZZLE_COLOR,
    PANEL,
    PLOT_BG,
    SCREEN_H,
    SCREEN_W,
    TEXT,
    TRACK,
    CachedText,
    DeltaBars,
    outline,
)

_FAN_RECT = (408, 6, 68, 36)
_WIFI_RECT = (408, 46, 68, 34)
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
_CHAMBER_RECT = (_BOX_XS[2], _BOX_Y, _BOX_W, _BOX_H)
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


_TEMP_CONTROLS: Dict[int, str] = {
    MainWidget.NOZZLE_TEMP: "nozzle",
    MainWidget.BED_TEMP: "bed",
    MainWidget.CHAMBER_TEMP: "chamber",
}

_HOTSPOTS: List[Tuple[int, int, int, int, str]] = []
_HOTSPOTS.append((*_FAN_RECT, "fan"))
_HOTSPOTS.append((*_WIFI_RECT, "wifi"))
_HOTSPOTS.extend(nav_hotspots())
for _card, _box_x in zip(HEATERS, _BOX_XS):
    _HOTSPOTS.append((_box_x, _BOX_Y, _BOX_W, _BOX_H, _card.key))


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
        self._pressed: Optional[str] = None
        self._chamber_pressed = False
        self._chamber_press = LongPress(
            self._long_chamber, self._short_chamber
        )
        self._chamber_layout: Optional[Tuple[object, ...]] = None
        self._text = CachedText()
        self._bars = DeltaBars()
        self._history: Deque[Tuple[float, float, float, Optional[float]]] = deque()
        self._last_sample = 0.0
        self._minute_base = 0.0
        self._gap_prev: List[Optional[Tuple[int, int]]] = [None, None, None]
        self._drawn_minute_base = 0.0
        self._last_plotted_ts = 0.0
        self._graph_needs_full = True

    def reset(self) -> None:
        self._chrome_drawn = False
        self._pressed = None
        self._chamber_pressed = False
        self._chamber_press.cancel()
        self._chamber_layout = None
        self._text.reset()
        self._bars.reset()
        self._drawn_minute_base = 0.0
        self._last_plotted_ts = 0.0
        self._gap_prev = [None, None, None]
        self._graph_needs_full = True

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        key = _TEMP_CONTROLS.get(widget)
        if key is not None:
            if key == "chamber":
                open_chamber_action(self.panel, self.state, ctx)
            else:
                open_heater_keypad(self.panel, self.state, ctx, key)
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
        key = _TEMP_CONTROLS.get(widget)
        if key is None:
            return False
        set_heater_target(self.state, ctx, key, value, Page.MAIN)
        return True

    def _long_chamber(self, ctx: ScreenContext) -> None:
        self._chamber_pressed = False
        self._pressed = None
        self._redraw_action("chamber", False)
        ctx.show_page(Page.TEMP_SETUP)

    def _short_chamber(self, ctx: ScreenContext) -> None:
        self._chamber_pressed = False
        self._pressed = None
        self._redraw_action("chamber", False)
        self._activate("chamber", ctx)

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._chamber_pressed:
                self._chamber_pressed = False
                if _in_rect(_CHAMBER_RECT, event.x, event.y):
                    self._chamber_press.release(ctx)
                else:
                    self._chamber_press.cancel()
                    self._pressed = None
                    self._redraw_action("chamber", False)
                return True
            if self._pressed is not None:
                self._redraw_action(self._pressed, False)
                self._pressed = None
            return False
        for left, top, width, height, action in _HOTSPOTS:
            if left <= event.x < left + width and top <= event.y < top + height:
                if self._pressed is not None:
                    self._redraw_action(self._pressed, False)
                self._pressed = action
                self._redraw_action(action, True)
                if action == "chamber":
                    self._chamber_pressed = True
                    self._chamber_press.start(ctx)
                else:
                    self._activate(action, ctx)
                return True
        return False

    def _redraw_action(self, action: str, pressed: bool) -> None:
        nav = nav_index(action)
        if nav is not None:
            draw_nav_button(self.panel, nav, "home", pressed)
            return
        if action in ("fan", "wifi"):
            self._draw_top_button(action, pressed)
            return
        for card, box_x in zip(HEATERS, _BOX_XS):
            if card.key == action:
                outline(
                    self.panel,
                    box_x,
                    _BOX_Y,
                    _BOX_W,
                    _BOX_H,
                    ACCENT if pressed else BORDER,
                )
                return

    def update(self) -> None:
        if not self._chrome_drawn:
            self.panel.send(visibility("t0", 0))
            self._draw_chrome()
            self._chrome_drawn = True
            self._text.reset()
            self._bars.reset()
        self._sync_heaters()
        self._sync_graph()

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "chamber":
            open_chamber_action(self.panel, self.state, ctx)
            return
        if action in ("nozzle", "bed"):
            open_heater_keypad(self.panel, self.state, ctx, action)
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

    def _draw_window(
        self, x: int, y: int, w: int, h: int, title: str
    ) -> None:
        fill(self.panel, x, y, w, h, PANEL)
        outline(self.panel, x, y, w, h, BORDER)
        fill(self.panel, x + 1, y + 1, w - 2, _HEADER_H - 1, HEADER)
        fill(self.panel, x + 1, y + _HEADER_H, w - 2, 1, BORDER)
        if title:
            text_font(
                self.panel, x + 10, y + 5, w - 20, 14, title, TEXT, HEADER, 1
            )

    def _draw_chrome(self) -> None:
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        draw_sidebar(self.panel, "home")
        self._draw_top_buttons()
        self._draw_heaters_window()
        self._draw_thermal_window()

    def _draw_top_button(self, action: str, pressed: bool = False) -> None:
        lines: Tuple[Tuple[str, Optional[int]], ...]
        if action == "fan":
            rect = _FAN_RECT
            lines = (("FAN/", 3), ("LIGHT", 17))
        else:
            rect = _WIFI_RECT
            lines = (("WIFI", None),)
        x, y, w, h = rect
        bg = ACCENT if pressed else BUTTON_BG
        border = TEXT if pressed else BORDER
        color = BG if pressed else ACCENT
        fill(self.panel, x, y, w, h, bg)
        outline(self.panel, x, y, w, h, border)
        for label, offset in lines:
            text_font(
                self.panel,
                x + 2,
                y + (h - 14) // 2 if offset is None else y + offset,
                w - 4,
                14,
                label,
                color,
                bg,
                1,
                1,
            )

    def _draw_top_buttons(self) -> None:
        self._draw_top_button("fan")
        self._draw_top_button("wifi")

    def _draw_heaters_window(self) -> None:
        self._draw_window(_HEATERS_X, _HEATERS_Y, _HEATERS_W, _HEATERS_H, "")
        for card, box_x in zip(HEATERS, _BOX_XS):
            fill(self.panel, box_x, _BOX_Y, _BOX_W, _BOX_H, HEATER_BG)
            outline(self.panel, box_x, _BOX_Y, _BOX_W, _BOX_H, BORDER)
            if card.key == "chamber":
                continue
            fill(self.panel, box_x + 4, _BOX_Y + 39, 98, 4, TRACK)
            text_font(
                self.panel,
                box_x + 4,
                _BOX_Y + 2,
                98,
                14,
                f"{card.title} C",
                card.color,
                HEATER_BG,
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
                MUTED,
                HEATER_BG,
                2,
                1,
            )

    def _draw_thermal_window(self) -> None:
        self._draw_window(_GRAPH_X, _GRAPH_Y, _GRAPH_W, _GRAPH_H, "Thermal")
        outline(self.panel, _PLOT_X, _PLOT_Y, _PLOT_W, _PLOT_H, BORDER)
        fill(self.panel, _GX, _GY, _GW, _GH, PLOT_BG)
        for label, y in (("300", 115), ("200", 156), ("100", 195), ("0", 236)):
            text_font(self.panel, 66, y, 28, 14, label, MUTED, PANEL, 1, 2)
        legend = (
            (196, "Nozzle", NOZZLE_COLOR, 70),
            (286, "Bed", BED_COLOR, 48),
            (354, "Chamber", CHAMBER_COLOR, 76),
        )
        for x, label, color, width in legend:
            fill(self.panel, x, 97, 12, 3, color)
            text_font(self.panel, x + 16, 91, width, 14, label, color, HEADER, 1, 0)
        time_labels = (
            (_GX, 0, "-30m"),
            (_GX + _GW // 3 - 22, 1, "-20m"),
            (_GX + 2 * _GW // 3 - 22, 1, "-10m"),
            (_GX + _GW - 44, 2, "now"),
        )
        for x, align, label in time_labels:
            text_font(self.panel, x, 249, 44, 14, label, MUTED, PANEL, 1, align)

    def _sync_heaters(self) -> None:
        mode, names = self.state.chamber_display_mode()
        chamber_kind = (
            "heater"
            if mode == "heater"
            else ("sensors" if names else "empty")
        )
        chamber_title = (
            self.state.chamber_display_title(15)
            if chamber_kind == "sensors"
            else "Chamber C"
        )
        layout_key = (chamber_kind, tuple(names), chamber_title)
        if layout_key != self._chamber_layout:
            self._chamber_layout = layout_key
            box_x = _BOX_XS[2]
            fill(
                self.panel,
                box_x + 1,
                _BOX_Y + 1,
                _BOX_W - 2,
                _BOX_H - 2,
                HEATER_BG,
            )
            if chamber_kind != "sensors":
                text_font(
                    self.panel,
                    box_x + 48,
                    _BOX_Y + 16,
                    8,
                    22,
                    "/",
                    MUTED,
                    HEATER_BG,
                    2,
                    1,
                )
                fill(self.panel, box_x + 4, _BOX_Y + 39, 98, 4, TRACK)
            if chamber_kind == "sensors" and len(names) == 2:
                fill(self.panel, box_x + 53, _BOX_Y + 18, 1, 18, BORDER)
            self._text.reset()
            self._bars.reset()
        self._text.set(self.panel,
            "heaters:title",
            _HEATERS_X + 10,
            _HEATERS_Y + 5,
            _HEATERS_W - 20,
            14,
            self.state.display_name[:40],
            TEXT,
            HEADER,
            1,
            0,
        )
        for card, box_x in zip(HEATERS, _BOX_XS):
            if card.key == "chamber":
                self._sync_chamber_card(card, box_x, chamber_kind, names, chamber_title)
                continue
            heater = heater_state(self.state, card.key)
            temp_range = self.state.temp_ranges.get(
                card.range_key, card.default_range
            )
            if heater is None:
                current_text = "X"
                target_text = "X"
                current_color = MUTED
                target_pco = MUTED
                power_width = 0
            else:
                current_text = str(int(round(heater.temperature)))
                target_text = str(int(round(heater.target)))
                current_color = heat_color(heater.temperature, temp_range)
                target_pco = target_color(heater.temperature, heater.target)
                power = max(0.0, min(1.0, heater.power))
                power_width = int(round(98 * power))
            self._text.set(self.panel,
                f"{card.key}:current",
                box_x + 2,
                _BOX_Y + 16,
                45,
                22,
                current_text,
                current_color,
                HEATER_BG,
                2,
                2,
            )
            self._text.set(self.panel,
                f"{card.key}:target",
                box_x + 57,
                _BOX_Y + 16,
                45,
                22,
                target_text,
                target_pco,
                HEATER_BG,
                2,
                0,
            )
            self._bars.set(self.panel,
                f"{card.key}:power",
                box_x + 4,
                _BOX_Y + 39,
                98,
                4,
                power_width,
                card.color,
            )

    def _sync_chamber_card(
        self,
        card: object,
        box_x: int,
        kind: str,
        names: List[str],
        title: str,
    ) -> None:
        self._text.set(self.panel,
            "chamber:label",
            box_x + 4,
            _BOX_Y + 2,
            98,
            14,
            title,
            CHAMBER_COLOR,
            HEATER_BG,
            1,
            0,
        )
        temp_range = self.state.temp_ranges.get(
            "chamber", getattr(card, "default_range", (0.0, 100.0))
        )
        if kind == "sensors":
            values = [
                self.state.temp_sensors.get(name) for name in names
            ]
            if len(names) == 1:
                temp = values[0]
                self._text.set(self.panel,
                    "chamber:left",
                    box_x + 4,
                    _BOX_Y + 16,
                    98,
                    22,
                    format_temp(temp),
                    heat_color(temp, temp_range) if temp is not None else MUTED,
                    HEATER_BG,
                    2,
                    2,
                )
                return
            for index, temp in enumerate(values[:2]):
                key = "chamber:left" if index == 0 else "chamber:right"
                x = box_x + 4 if index == 0 else box_x + 57
                self._text.set(self.panel,
                    key,
                    x,
                    _BOX_Y + 16,
                    45,
                    22,
                    format_temp(temp),
                    heat_color(temp, temp_range) if temp is not None else MUTED,
                    HEATER_BG,
                    2,
                    2,
                )
            return
        heater = self.state.chamber if kind == "heater" else None
        if heater is None:
            current_text = "X"
            target_text = "X"
            current_color = MUTED
            target_pco = MUTED
            power_width = 0
        else:
            current_text = str(int(round(heater.temperature)))
            target_text = str(int(round(heater.target)))
            current_color = heat_color(heater.temperature, temp_range)
            target_pco = target_color(heater.temperature, heater.target)
            power = max(0.0, min(1.0, heater.power))
            power_width = int(round(98 * power))
        self._text.set(self.panel,
            "chamber:current",
            box_x + 2,
            _BOX_Y + 16,
            45,
            22,
            current_text,
            current_color,
            HEATER_BG,
            2,
            2,
        )
        self._text.set(self.panel,
            "chamber:target",
            box_x + 57,
            _BOX_Y + 16,
            45,
            22,
            target_text,
            target_pco,
            HEATER_BG,
            2,
            0,
        )
        self._bars.set(self.panel,
            "chamber:power",
            box_x + 4,
            _BOX_Y + 39,
            98,
            4,
            power_width,
            CHAMBER_COLOR,
        )

    def _snapshot(self) -> Tuple[float, float, Optional[float]]:
        return (
            self.state.extruder.temperature,
            self.state.bed.temperature,
            self.state.chamber_display_temperature(),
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
        pending = []
        for sample in reversed(self._history):
            if sample[0] <= self._last_plotted_ts:
                break
            pending.append(sample)
        for sample in reversed(pending):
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
            line(self.panel, _GX, y, _GX + _GW - 1, y, GRID)
        for index in (1, 2):
            x = _GX + int(round((_GW - 1) * index / 3))
            line(self.panel, x, _GY, x, _GY + _GH - 1, GRID)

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
        fill(self.panel, _GX, _GY, _GW, _GH, PLOT_BG)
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
            (NOZZLE_COLOR, BED_COLOR, CHAMBER_COLOR)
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
            (NOZZLE_COLOR, BED_COLOR, CHAMBER_COLOR)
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


def _in_rect(
    rect: Tuple[int, int, int, int], x: int, y: int
) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height
