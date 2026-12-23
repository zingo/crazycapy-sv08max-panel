"""Custom canvas printing monitor for the dark theme."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ...compat.sv08max.pages import Page
from ...formatting import format_duration_compact
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...theme import heat_color, target_color
from ...ui.draw import fill, text_font, wrap_lines
from .common.heaters import (
    HEATERS,
    heater_state,
    open_heater_keypad,
    set_heater_target,
)
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_BG,
    HEADER,
    MUTED,
    PANEL,
    PLOT_BG,
    SCREEN_H,
    SCREEN_W,
    STOP_BG,
    STOP_BORDER,
    TEXT,
    TRACK,
    WARNING,
    CachedText,
    DeltaBars,
    draw_button,
    draw_button_frame,
    outline,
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

_HEATER_WIDGETS = {0: "nozzle", 1: "bed", 8: "chamber"}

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
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        self._drawn = False
        self._text.reset()
        self._bars.reset()
        self._message_key = ""
        self._redraw_message = bool(self._message_lines)
        self._pressed = None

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

    def _redraw_action(self, action: str, pressed: bool) -> None:
        for index, (x, y, w, h, candidate) in enumerate(_BUTTONS):
            if candidate != action:
                continue
            label = _ACTIONS[index][1]
            if action == "pause":
                label = (
                    "RESUME"
                    if self.state.print_state == "paused"
                    else "PAUSE"
                )
            stop = action == "stop"
            draw_button(
                self.panel,
                (x, y, w, h),
                label,
                STOP_BG if stop else BUTTON_BG,
                STOP_BORDER if stop else BORDER,
                TEXT,
                height=16,
                pressed=pressed,
            )
            return
        y = _CARD_YS[("nozzle", "bed", "chamber").index(action)]
        outline(
            self.panel,
            _CARD_X,
            y,
            _CARD_W,
            _CARD_H,
            ACCENT if pressed else BORDER,
        )

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        key = _HEATER_WIDGETS.get(widget)
        if key is not None:
            open_heater_keypad(self.panel, self.state, ctx, key)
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
        key = _HEATER_WIDGETS.get(widget)
        if key is None:
            return False
        set_heater_target(self.state, ctx, key, value)
        return True

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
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
                self._activate(action, ctx)
                return True
        return False

    def animate(self, now: float) -> None:
        pass

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action in ("nozzle", "bed", "chamber"):
            open_heater_keypad(self.panel, self.state, ctx, action)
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
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)

        fill(self.panel, _HEADER_X, _HEADER_Y, _HEADER_W, _HEADER_H, PANEL)
        outline(self.panel,
            _HEADER_X, _HEADER_Y, _HEADER_W, _HEADER_H, BORDER
        )

        fill(self.panel, _MSG_X, _MSG_Y, _MSG_W, _MSG_H, PANEL)
        outline(self.panel, _MSG_X, _MSG_Y, _MSG_W, _MSG_H, BORDER)
        fill(
            self.panel,
            _MSG_X + 1,
            _MSG_Y + 1,
            _MSG_W - 2,
            _MSG_HEADER_H - 1,
            HEADER,
        )
        text_font(
            self.panel,
            _MSG_X + 8,
            _MSG_Y + 3,
            140,
            12,
            "MESSAGES",
            TEXT,
            HEADER,
            1,
            0,
        )

        for card, y in zip(HEATERS, _CARD_YS):
            fill(self.panel, _CARD_X, y, _CARD_W, _CARD_H, PANEL)
            outline(self.panel, _CARD_X, y, _CARD_W, _CARD_H, BORDER)
            text_font(
                self.panel,
                _CARD_X + 5,
                y + 2,
                _CARD_W - 10,
                10,
                card.title,
                MUTED,
                PANEL,
                1,
                0,
            )
            fill(self.panel, _CARD_X + 5, y + 33, _CARD_W - 10, 3, TRACK)

        for x, y, w, h, action in _BUTTONS:
            stop = action == "stop"
            draw_button_frame(
                self.panel,
                (x, y, w, h),
                STOP_BG if stop else BUTTON_BG,
                STOP_BORDER if stop else BORDER,
            )

        fill(
            self.panel,
            _PROGRESS_X,
            _PROGRESS_Y,
            _PROGRESS_W,
            _PROGRESS_H,
            TRACK,
        )
        outline(self.panel,
            _PROGRESS_X,
            _PROGRESS_Y,
            _PROGRESS_W,
            _PROGRESS_H,
            BORDER,
        )

    def _sync_header(self) -> None:
        filename = self.state.filename or "-"
        if len(filename) > 34:
            filename = "..." + filename[-31:]
        self._text.set(self.panel,
            "filename", 18, _HEADER_Y + 5, 304, 18, filename,
            TEXT, PANEL, 2, 0
        )
        state = self.state.print_state
        if state == "paused":
            status, color = "PAUSED", WARNING
        elif state == "printing":
            status, color = "PRINTING", ACCENT
        else:
            status, color = state.upper() or "IDLE", MUTED
        self._text.set(self.panel,
            "status", 330, _HEADER_Y + 5, 134, 18, status,
            color, PANEL, 2, 1
        )

    def _sync_heaters(self) -> None:
        for card, y in zip(HEATERS, _CARD_YS):
            key = card.key
            heater = heater_state(self.state, key)
            if heater is None:
                self._text.set(
                    self.panel,
                    f"{key}:cur",
                    _CARD_X + 5,
                    y + 12,
                    30,
                    16,
                    "X",
                    MUTED,
                    PANEL,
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
                    MUTED,
                    PANEL,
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
                    ACCENT,
                )
                continue
            temp_range = self.state.temp_ranges.get(
                card.range_key, card.default_range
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
                PANEL,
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
                PANEL,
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
                ACCENT,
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
                TEXT,
                STOP_BG if action == "stop" else BUTTON_BG,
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
            TEXT, BG, 2, 0
        )
        self._text.set(self.panel,
            "time", 136, 204, 140, 18, f"{elapsed}/{total}",
            TEXT, BG, 2, 1
        )
        self._text.set(self.panel,
            "layer", 280, 204, 100, 18, layer,
            MUTED, BG, 2, 1
        )
        self._text.set(self.panel,
            "percent", 384, 204, 86, 18, f"{percent}%",
            ACCENT, BG, 2, 1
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
            ACCENT,
        )

    def _draw_messages(self) -> None:
        fill(
            self.panel,
            _MSG_BODY_X,
            _MSG_BODY_Y,
            _MSG_BODY_W,
            _MSG_BODY_H,
            PLOT_BG,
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
                MUTED,
                PLOT_BG,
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
                TEXT,
                PLOT_BG,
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
