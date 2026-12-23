"""Custom canvas printing monitor for the dark theme."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ...compat.sv08max.pages import Page
from ...formatting import format_duration_compact
from ...moonraker.state import Heater, PrinterState, clamp_temperature
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.keypad import open_temperature_keypad
from ...theme import (
    BED_RANGE,
    CHAMBER_RANGE,
    EXTRUDER_RANGE,
    heat_color,
    target_color,
)
from ...ui.draw import fill, text_font, wrap_lines
from .style import (
    ACCENT as _ACCENT,
)
from .style import (
    BG as _BG,
)
from .style import (
    BORDER as _BORDER,
)
from .style import (
    BUTTON_BG as _BUTTON,
)
from .style import (
    HEADER as _HEADER,
)
from .style import (
    MUTED as _MUTED,
)
from .style import (
    PANEL as _PANEL,
)
from .style import (
    PLOT_BG as _PLOT_BG,
)
from .style import (
    SCREEN_H,
    SCREEN_W,
    CachedText,
    DeltaBars,
    outline,
)
from .style import (
    STOP_BG as _STOP_BG,
)
from .style import (
    STOP_BORDER as _STOP_BORDER,
)
from .style import (
    TEXT as _TEXT,
)
from .style import (
    TRACK as _TRACK,
)
from .style import (
    WARNING as _WARNING,
)

_HEADER_X = 10
_HEADER_Y = 38
_HEADER_W = 460
_HEADER_H = 26

_MSG_X = 10
_MSG_Y = 68
_MSG_W = 382
_MSG_H = 128
_MSG_HEADER_H = 16
_MSG_BODY_X = 11
_MSG_BODY_Y = 85
_MSG_BODY_W = 380
_MSG_BODY_H = 110

_CARD_X = 400
_CARD_W = 70
_CARD_H = 40
_CARD_YS = (68, 111, 154)

_BUTTON_X = 10
_BUTTON_Y = 6
_BUTTON_W = 73
_BUTTON_H = 28
_BUTTON_GAP = 4

_PROGRESS_X = 10
_PROGRESS_Y = 234
_PROGRESS_W = 460
_PROGRESS_H = 20

_CARDS = (
    ("nozzle", "Nozzle", "extruder", "extruder", EXTRUDER_RANGE),
    ("bed", "Bed", "heater_bed", "bed", BED_RANGE),
    ("chamber", "Chamber", "chamber_temp", "chamber", CHAMBER_RANGE),
)
_CARD_BY_KEY = {
    key: (title, heater, range_key, default_range)
    for key, title, heater, range_key, default_range in _CARDS
}

_ACTIONS = (
    ("wifi", "WIFI"),
    ("fan", "FANS"),
    ("operate", "ADJUST"),
    ("filament", "FILAMENT"),
    ("pause", "PAUSE"),
    ("stop", "STOP"),
)
_BUTTONS: List[Tuple[int, int, int, int, str]] = []
for _index, (_action, _label) in enumerate(_ACTIONS):
    _x = _BUTTON_X + _index * (_BUTTON_W + _BUTTON_GAP)
    _BUTTONS.append((_x, _BUTTON_Y, _BUTTON_W, _BUTTON_H, _action))

_HOTSPOTS: List[Tuple[int, int, int, int, str]] = []
for _key, _y in zip(("nozzle", "bed", "chamber"), _CARD_YS):
    _HOTSPOTS.append((_CARD_X, _y, _CARD_W, _CARD_H, _key))
for _x, _y, _w, _h, _action in _BUTTONS:
    _HOTSPOTS.append((_x, _y, _w, _h, _action))


class PrintingScreen:
    page = Page.PRINTING

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = 1,
    ) -> None:
        self.panel = panel
        self.state = state
        self.display_page = display_page
        self._drawn = False
        self._text = CachedText()
        self._bars = DeltaBars()
        self._message_key = ""
        self._message_lines: List[str] = []
        self._redraw_message = False

    def reset(self) -> None:
        self._drawn = False
        self._text.reset()
        self._bars.reset()
        self._message_key = ""
        self._redraw_message = bool(self._message_lines)

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            self._draw_chrome()
            self._drawn = True
            self._draw_messages()
            self._redraw_message = False
        self._sync_header()
        self._sync_heaters()
        self._sync_buttons()
        self._sync_progress()
        if self._redraw_message:
            self._draw_messages()
            self._redraw_message = False

    def append_message(self, value: str, source: str = "") -> None:
        key = f"{source}:{value}"
        if key == self._message_key:
            return
        self._message_key = key
        entry = _message_text(value, source)
        self._message_lines.extend(wrap_lines(entry, 62))
        self._message_lines = self._message_lines[-32:]
        self._redraw_message = True

    def show_message(self, value: str, source: str = "") -> None:
        self.append_message(value, source)
        if self._redraw_message and self._drawn:
            self._draw_messages()
            self._redraw_message = False

    def clear_message(self) -> None:
        if not self._message_key and not self._message_lines:
            return
        self._message_key = ""
        self._message_lines = []
        self._redraw_message = False
        if self._drawn:
            self._draw_messages()

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget in (0, 1, 8):
            key = {0: "nozzle", 1: "bed", 8: "chamber"}[widget]
            self._open_keypad(key, ctx)
            return True
        if widget == 2:
            ctx.show_page(Page.FAN_LED)
            return True
        if widget == 3:
            self._toggle_pause(ctx)
            return True
        if widget == 4:
            ctx.show_page(Page.IF_STOP)
            return True
        if widget == 5:
            ctx.show_page(Page.OPERATE)
            return True
        if widget == 6:
            ctx.show_page(Page.WIFI_DIALOG)
            return True
        if widget == 7:
            self._open_filament(ctx)
            return True
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        controls = {
            0: ("extruder", "extruder"),
            1: ("heater_bed", "bed"),
            8: ("chamber_temp", "chamber"),
        }
        control = controls.get(widget)
        if control is None:
            return False
        heater, key = control
        target = clamp_temperature(
            max(0, value), self.state.temp_ranges, key
        )
        ctx.run_gcode(
            f"SET_HEATER_TEMPERATURE HEATER={heater} TARGET={target}"
        )
        ctx.return_page()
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

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action in ("nozzle", "bed", "chamber"):
            self._open_keypad(action, ctx)
        elif action == "fan":
            ctx.show_page(Page.FAN_LED)
        elif action == "operate":
            ctx.show_page(Page.OPERATE)
        elif action == "filament":
            self._open_filament(ctx)
        elif action == "pause":
            self._toggle_pause(ctx)
        elif action == "stop":
            ctx.show_page(Page.IF_STOP)
        elif action == "wifi":
            ctx.show_page(Page.WIFI_DIALOG)

    def _open_keypad(self, key: str, ctx: ScreenContext) -> None:
        _title, heater, range_key, _default_range = _CARD_BY_KEY[key]
        label = _CARD_BY_KEY[key][0]
        open_temperature_keypad(
            self.panel,
            self.state,
            ctx,
            heater,
            range_key,
            label,
        )

    def _toggle_pause(self, ctx: ScreenContext) -> None:
        ctx.run_gcode(
            "PAUSE" if self.state.print_state == "printing" else "RESUME"
        )

    def _open_filament(self, ctx: ScreenContext) -> None:
        ctx.show_page(
            Page.PAUSE_TIP
            if self.state.print_state == "printing"
            else Page.PRINT_FILAMENT
        )

    def _draw_chrome(self) -> None:
        self._text.reset()
        self._bars.reset()
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, _BG)

        fill(self.panel, _HEADER_X, _HEADER_Y, _HEADER_W, _HEADER_H, _PANEL)
        outline(self.panel,
            _HEADER_X, _HEADER_Y, _HEADER_W, _HEADER_H, _BORDER
        )

        fill(self.panel, _MSG_X, _MSG_Y, _MSG_W, _MSG_H, _PANEL)
        outline(self.panel, _MSG_X, _MSG_Y, _MSG_W, _MSG_H, _BORDER)
        fill(
            self.panel,
            _MSG_X + 1,
            _MSG_Y + 1,
            _MSG_W - 2,
            _MSG_HEADER_H - 1,
            _HEADER,
        )
        text_font(
            self.panel,
            _MSG_X + 8,
            _MSG_Y + 3,
            140,
            12,
            "MESSAGES",
            _TEXT,
            _HEADER,
            1,
            0,
        )

        for (key, title, _heater, _range, _default), y in zip(_CARDS, _CARD_YS):
            fill(self.panel, _CARD_X, y, _CARD_W, _CARD_H, _PANEL)
            outline(self.panel, _CARD_X, y, _CARD_W, _CARD_H, _BORDER)
            text_font(
                self.panel,
                _CARD_X + 5,
                y + 2,
                _CARD_W - 10,
                10,
                title,
                _MUTED,
                _PANEL,
                1,
                0,
            )
            fill(self.panel, _CARD_X + 5, y + 33, _CARD_W - 10, 3, _TRACK)

        for x, y, w, h, action in _BUTTONS:
            stop = action == "stop"
            fill(self.panel, x, y, w, h, _STOP_BG if stop else _BUTTON)
            outline(self.panel,
                x, y, w, h, _STOP_BORDER if stop else _BORDER
            )

        fill(
            self.panel,
            _PROGRESS_X,
            _PROGRESS_Y,
            _PROGRESS_W,
            _PROGRESS_H,
            _TRACK,
        )
        outline(self.panel,
            _PROGRESS_X,
            _PROGRESS_Y,
            _PROGRESS_W,
            _PROGRESS_H,
            _BORDER,
        )

    def _sync_header(self) -> None:
        filename = self.state.filename or "-"
        if len(filename) > 34:
            filename = "..." + filename[-31:]
        self._text.set(self.panel,
            "filename", 18, _HEADER_Y + 5, 304, 18, filename,
            _TEXT, _PANEL, 2, 0
        )
        state = self.state.print_state
        if state == "paused":
            status, color = "PAUSED", _WARNING
        elif state == "printing":
            status, color = "PRINTING", _ACCENT
        else:
            status, color = state.upper() or "IDLE", _MUTED
        self._text.set(self.panel,
            "status", 330, _HEADER_Y + 5, 134, 18, status,
            color, _PANEL, 2, 1
        )

    def _heater_for(self, key: str) -> Optional[Heater]:
        if key == "nozzle":
            return self.state.extruder
        if key == "bed":
            return self.state.bed
        return self.state.chamber

    def _sync_heaters(self) -> None:
        for (key, _title, _heater, range_key, default_range), y in zip(
            _CARDS, _CARD_YS
        ):
            heater = self._heater_for(key)
            if heater is None:
                self._text.set(
                    self.panel,
                    f"{key}:cur",
                    _CARD_X + 5,
                    y + 12,
                    30,
                    16,
                    "X",
                    _MUTED,
                    _PANEL,
                    2,
                    0,
                )
                self._text.set(
                    self.panel,
                    f"{key}:target",
                    _CARD_X + 34,
                    y + 15,
                    31,
                    12,
                    "/ X",
                    _MUTED,
                    _PANEL,
                    1,
                    1,
                )
                self._bars.set(
                    self.panel,
                    key,
                    _CARD_X + 5,
                    y + 33,
                    _CARD_W - 10,
                    3,
                    0,
                    _ACCENT,
                )
                continue
            temp_range = self.state.temp_ranges.get(
                range_key, default_range
            )
            self._text.set(
                self.panel,
                f"{key}:cur",
                _CARD_X + 5,
                y + 12,
                30,
                16,
                str(int(round(heater.temperature))),
                heat_color(heater.temperature, temp_range),
                _PANEL,
                2,
                0,
            )
            self._text.set(
                self.panel,
                f"{key}:target",
                _CARD_X + 34,
                y + 15,
                31,
                12,
                f"/ {int(round(heater.target))}",
                target_color(heater.temperature, heater.target),
                _PANEL,
                1,
                1,
            )
            power = max(0.0, min(1.0, heater.power))
            self._bars.set(
                self.panel,
                key,
                _CARD_X + 5,
                y + 33,
                _CARD_W - 10,
                3,
                int(round((_CARD_W - 10) * power)),
                _ACCENT,
            )

    def _sync_buttons(self) -> None:
        for index, (x, y, w, h, action) in enumerate(_BUTTONS):
            label = _ACTIONS[index][1]
            if action == "pause":
                label = (
                    "RESUME"
                    if self.state.print_state == "paused"
                    else "PAUSE"
                )
            self._text.set(self.panel,
                f"btn:{action}",
                x + 2,
                y + 6,
                w - 4,
                16,
                label,
                _TEXT,
                _STOP_BG if action == "stop" else _BUTTON,
                1,
                1,
            )

    def _sync_progress(self) -> None:
        state = self.state
        speed = state.print_speed / 60.0 * state.print_speed_factor
        elapsed = format_duration_compact(state.print_duration)
        total_seconds = state.estimated_total or state.total_duration
        total = format_duration_compact(total_seconds)
        layer = (
            f"{state.layer_current}/{state.layer_total}"
            if state.layer_total
            else ""
        )
        percent = int(round(max(0.0, min(100.0, state.progress))))
        self._text.set(self.panel,
            "speed", 12, 204, 120, 18, f"{int(round(speed))}mm/s",
            _TEXT, _BG, 2, 0
        )
        self._text.set(self.panel,
            "time", 136, 204, 140, 18, f"{elapsed}/{total}",
            _TEXT, _BG, 2, 1
        )
        self._text.set(self.panel,
            "layer", 280, 204, 100, 18, layer,
            _MUTED, _BG, 2, 1
        )
        self._text.set(self.panel,
            "percent", 384, 204, 86, 18, f"{percent}%",
            _ACCENT, _BG, 2, 1
        )
        width = int(round((_PROGRESS_W - 2) * percent / 100.0))
        self._bars.set(
            self.panel,
            "progress",
            _PROGRESS_X + 1,
            _PROGRESS_Y + 1,
            _PROGRESS_W - 2,
            _PROGRESS_H - 2,
            width,
            _ACCENT,
        )

    def _draw_messages(self) -> None:
        fill(
            self.panel,
            _MSG_BODY_X,
            _MSG_BODY_Y,
            _MSG_BODY_W,
            _MSG_BODY_H,
            _PLOT_BG,
        )
        lines = self._message_lines[-8:]
        if not lines:
            text_font(
                self.panel,
                _MSG_BODY_X + 6,
                _MSG_BODY_Y + 4,
                _MSG_BODY_W - 12,
                12,
                "No messages",
                _MUTED,
                _PLOT_BG,
                1,
                0,
            )
            return
        for index, line in enumerate(lines):
            text_font(
                self.panel,
                _MSG_BODY_X + 6,
                _MSG_BODY_Y + 2 + index * 13,
                _MSG_BODY_W - 12,
                12,
                line,
                _TEXT,
                _PLOT_BG,
                1,
                0,
            )


def _message_text(value: str, source: str) -> str:
    text = value.strip()
    for prefix in ("Klipper: ", "Display: "):
        if text.startswith(prefix):
            text = text[len(prefix) :]
    source = source.strip()
    for prefix in ("Klipper: ", "Display: "):
        if source.startswith(prefix):
            source = source[len(prefix) :]
    if source and source not in ("Klipper", "Display"):
        return f"{source}: {text}"
    return text
