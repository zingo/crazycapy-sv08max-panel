"""Shared helpers and canvas bases for custom themes with their own main pages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..chamber import format_temp
from ..compat.sv08max.pages import Page
from ..moonraker.state import PrinterState
from ..panel.protocol import TouchEvent, visibility
from ..screens.base import ScreenContext
from ..theme import heat_color, target_color
from ..ui.draw import fill, text_font
from .dark.common.heaters import (
    HEATERS,
    heater_state,
    open_heater_keypad,
)
from .dark.common.nav import _ICON_BITMAPS
from .dark.main import MainScreen as DarkMainScreen
from .dark.printing import PrintingScreen as DarkPrintingScreen
from .thermal_graph import ThermalGraph

Rect = Tuple[int, int, int, int]


@dataclass(frozen=True)
class Readout:
    key: str
    title: str
    current: str
    target: str
    has_target: bool
    power: float
    level: float
    color: Optional[int]
    target_color: Optional[int]


def heater_readouts(state: PrinterState, chamber_title_chars: int = 14) -> List[Readout]:
    readings: List[Readout] = []
    for card in HEATERS:
        temp_range = state.temp_ranges.get(card.range_key, card.default_range)
        low, high = temp_range
        span = max(high - low, 1.0)
        if card.key == "chamber":
            mode, names = state.chamber_display_mode()
            if mode == "sensors":
                values = [state.temp_sensors.get(name) for name in names]
                first = values[0] if values else None
                second = values[1] if len(values) > 1 else None
                readings.append(
                    Readout(
                        key="chamber",
                        title=state.chamber_display_title(chamber_title_chars),
                        current=format_temp(first),
                        target=format_temp(second) if len(values) > 1 else "",
                        has_target=len(values) > 1,
                        power=0.0,
                        level=(
                            max(0.0, min(1.0, (first - low) / span)) if first is not None else 0.0
                        ),
                        color=heat_color(first, temp_range) if first is not None else None,
                        target_color=(
                            heat_color(second, temp_range) if second is not None else None
                        ),
                    )
                )
                continue
            heater = state.chamber if mode == "heater" else None
        else:
            heater = heater_state(state, card.key)
        if heater is None:
            readings.append(Readout(card.key, card.title, "X", "X", True, 0.0, 0.0, None, None))
            continue
        readings.append(
            Readout(
                key=card.key,
                title=card.title,
                current=str(int(round(heater.temperature))),
                target=str(int(round(heater.target))),
                has_target=True,
                power=max(0.0, min(1.0, heater.power)),
                level=max(0.0, min(1.0, (heater.temperature - low) / span)),
                color=heat_color(heater.temperature, temp_range),
                target_color=target_color(heater.temperature, heater.target),
            )
        )
    return readings


def draw_icon(
    panel, name: str, left: int, top: int, color: int, size: int = 24
) -> None:
    rows = _ICON_BITMAPS.get(name, ())
    if not rows:
        return
    for dy in range(size):
        row = rows[dy * len(rows) // size]
        start = None
        for dx in range(size + 1):
            bit = dx < size and row[dx * len(row) // size] == "#"
            if bit and start is None:
                start = dx
            elif not bit and start is not None:
                fill(panel, left + start, top + dy, dx - start, 1, color)
                start = None


def contains(rect: Rect, x: int, y: int) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def draw_button_box(
    panel,
    rect: Rect,
    label: str,
    *,
    bg: int,
    border: int,
    color: int,
    font: int = 1,
    height: int = 12,
) -> None:
    x, y, w, h = rect
    fill(panel, x, y, w, h, bg)
    fill(panel, x, y, w, 1, border)
    fill(panel, x, y + h - 1, w, 1, border)
    fill(panel, x, y, 1, h, border)
    fill(panel, x + w - 1, y, 1, h, border)
    text_font(
        panel,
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


class CustomMainBase(DarkMainScreen):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._thermal_graph_rect: Optional[Rect] = None

    def reset(self) -> None:
        super().reset()
        self._drawn = False
        if getattr(self, "_thermal_graph_rect", None) is not None:
            self._thermal_graph.reset_view()

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            self._draw_chrome()
            self._drawn = True
        self._sync_values()
        self._sync_graph()

    def _draw_chrome(self) -> None:
        raise NotImplementedError

    def _sync_values(self) -> None:
        raise NotImplementedError

    def _graph_spec(self) -> Optional[Tuple[Rect, Tuple[int, ...], int, int]]:
        return None

    def _sync_graph(self) -> None:
        spec = self._graph_spec()
        if spec is None:
            return
        rect, colors, bg, grid = spec
        if self._thermal_graph_rect != rect:
            self._thermal_graph = self._make_graph(rect, colors, bg, grid)
            self._thermal_graph_rect = rect
        self._thermal_graph.sync()

    def _make_graph(self, rect, colors, bg, grid) -> ThermalGraph:
        return ThermalGraph(self.panel, self._snapshot, rect, colors, bg, grid)

    def _hotspots(self) -> List[Tuple[Rect, str]]:
        return []

    def _rect_for(self, action: str) -> Optional[Rect]:
        for rect, candidate in self._hotspots():
            if candidate == action:
                return rect
        return None

    def _long_chamber(self, ctx: ScreenContext) -> None:
        self._chamber_pressed = False
        ctx.show_page(Page.TEMP_SETUP)

    def _short_chamber(self, ctx: ScreenContext) -> None:
        self._chamber_pressed = False
        self._activate("chamber", ctx)

    def _redraw_action(self, action: str, pressed: bool) -> None:
        pass

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._chamber_pressed:
                self._chamber_pressed = False
                chamber_rect = self._rect_for("chamber")
                if chamber_rect is not None and contains(chamber_rect, event.x, event.y):
                    self._chamber_press.release(ctx)
                else:
                    self._chamber_press.cancel()
                return True
            return False
        for rect, action in self._hotspots():
            if not contains(rect, event.x, event.y):
                continue
            if action == "chamber":
                self._chamber_pressed = True
                self._chamber_press.start(ctx)
            else:
                self._activate(action, ctx)
            return True
        return False

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action in ("home", "main"):
            ctx.show_page(Page.MAIN)
        elif action == "move":
            ctx.show_page(Page.MOVE)
        elif action == "files":
            ctx.show_page(Page.FILES)
        elif action in ("settings", "setup"):
            ctx.show_page(Page.SYSTEM)
        elif action in ("fan", "light"):
            ctx.show_page(Page.FAN_LED)
        elif action == "wifi":
            ctx.show_page(Page.WIFI_DIALOG)
        elif action == "chamber":
            from ..screens.keypad import open_chamber_action

            open_chamber_action(self.panel, self.state, ctx)
        elif action in ("nozzle", "bed"):
            open_heater_keypad(self.panel, self.state, ctx, action)


class CustomPrintingBase(DarkPrintingScreen):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._thermal_graph: Optional[ThermalGraph] = None
        self._thermal_graph_rect: Optional[Rect] = None

    def reset(self) -> None:
        super().reset()
        self._drawn = False
        if self._thermal_graph is not None:
            self._thermal_graph.reset_view()

    def _snapshot(self) -> Tuple[float, float, Optional[float]]:
        return (
            self.state.extruder.temperature,
            self.state.bed.temperature,
            self.state.chamber_display_temperature(),
        )

    def append_message(self, value: str, source: str = "") -> None:
        key = f"{source}:{value}"
        if key == self._message_key:
            return
        self._message_key = key
        entry = f"{source}: {value}" if source else value
        self._message_lines.extend([entry[-60:]])
        self._message_lines = self._message_lines[-8:]

    def show_message(self, value: str, source: str = "") -> None:
        self.append_message(value, source)

    def clear_message(self) -> None:
        if not self._message_key and not self._message_lines:
            return
        self._message_key = ""
        self._message_lines = []

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            self._draw_chrome()
            self._drawn = True
        self._sync_values()
        self._sync_graph()

    def _draw_chrome(self) -> None:
        raise NotImplementedError

    def _sync_values(self) -> None:
        raise NotImplementedError

    def _graph_spec(self) -> Optional[Tuple[Rect, Tuple[int, ...], int, int]]:
        return None

    def _sync_graph(self) -> None:
        spec = self._graph_spec()
        if spec is None:
            return
        rect, colors, bg, grid = spec
        if self._thermal_graph is None or self._thermal_graph_rect != rect:
            self._thermal_graph = ThermalGraph(self.panel, self._snapshot, rect, colors, bg, grid)
            self._thermal_graph_rect = rect
        self._thermal_graph.sync()

    def _hotspots(self) -> List[Tuple[Rect, str]]:
        return []

    def _rect_for(self, action: str) -> Optional[Rect]:
        for rect, candidate in self._hotspots():
            if candidate == action:
                return rect
        return None

    def _long_chamber(self, ctx: ScreenContext) -> None:
        self._chamber_pressed = False
        ctx.show_page(Page.TEMP_SETUP)

    def _short_chamber(self, ctx: ScreenContext) -> None:
        self._chamber_pressed = False
        self._activate("chamber", ctx)

    def _redraw_action(self, action: str, pressed: bool) -> None:
        pass

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._chamber_pressed:
                self._chamber_pressed = False
                chamber_rect = self._rect_for("chamber")
                if chamber_rect is not None and contains(chamber_rect, event.x, event.y):
                    self._chamber_press.release(ctx)
                else:
                    self._chamber_press.cancel()
                return True
            return False
        for rect, action in self._hotspots():
            if not contains(rect, event.x, event.y):
                continue
            if action == "chamber":
                self._chamber_pressed = True
                self._chamber_press.start(ctx)
            else:
                self._activate(action, ctx)
            return True
        return False

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "chamber":
            from ..screens.keypad import open_chamber_action

            open_chamber_action(self.panel, self.state, ctx)
        elif action in ("nozzle", "bed"):
            open_heater_keypad(self.panel, self.state, ctx, action)
        elif action in ("fan", "light"):
            ctx.show_page(Page.FAN_LED)
        elif action == "wifi":
            ctx.show_page(Page.WIFI_DIALOG)
        elif action == "operate":
            ctx.show_page(Page.OPERATE)
        elif action == "filament":
            self._open_filament(ctx)
        elif action == "pause":
            self._toggle_pause(ctx)
        elif action == "stop":
            ctx.show_page(Page.IF_STOP)
