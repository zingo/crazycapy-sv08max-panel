"""Compatibility-mode printing page (read-only dashboard)."""

from __future__ import annotations

from ..compat.sv08max.objects import (
    PRINT_BED_TARGET,
    PRINT_BED_TEMP,
    PRINT_CHAMBER_TARGET,
    PRINT_CHAMBER_TEMP,
    PRINT_FILENAME,
    PRINT_NOZZLE_TARGET,
    PRINT_NOZZLE_TEMP,
    PRINT_PERCENT,
    PRINT_PROGRESS,
    PRINT_REMAINING,
    PRINT_SPEED,
)
from ..compat.sv08max.pages import Page
from ..formatting import format_duration_compact
from ..moonraker.state import PrinterState, clamp_temperature
from ..panel.protocol import TouchEvent, visibility
from ..panel.serial import Panel
from ..theme import OFF, heat_color, rgb565, target_color
from ..ui.draw import fill, text, wrap_lines
from .base import BaseScreen, ScreenContext
from .keypad import open_chamber_action, open_temperature_keypad
from .press import LongPress
from .widgets import TftWriter

_NOZZLE = 0
_BED = 1
_FAN_LED = 2
_PAUSE_RESUME = 3
_STOP = 4
_WIFI = 6
_CHAMBER = 8
_MESSAGE_X = 29
_MESSAGE_Y = 45
_MESSAGE_W = 310
_MESSAGE_H = 160
_MESSAGE_BG = rgb565(57, 60, 65)
_MESSAGE_TEXT = rgb565(236, 239, 244)
_LAYER_X = 264
_LAYER_W = 75


class PrintingScreen(BaseScreen):
    page = Page.PRINTING

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = Page.PRINTING.value,
    ) -> None:
        self.panel = panel
        self.state = state
        self.display_page = Page.PRINTING.value
        self.writer = TftWriter(panel)
        self._message_key = ""
        self._message_lines: list[str] = []
        self._redraw_message = False
        self._layer_text = ""
        self._layer_bg = rgb565(57, 60, 65)
        self._chamber_press = LongPress(
            self._long_chamber, self._short_chamber
        )

    def reset(self) -> None:
        self.writer.reset()
        self._message_key = ""
        self._redraw_message = bool(self._message_lines)
        self._layer_text = ""
        self._chamber_press.cancel()

    def _long_chamber(self, ctx: ScreenContext) -> None:
        ctx.show_page(Page.TEMP_SETUP)

    def _short_chamber(self, ctx: ScreenContext) -> None:
        open_chamber_action(self.panel, self.state, ctx)

    def handle_component_release(
        self, widget: int, ctx: ScreenContext
    ) -> bool:
        if widget == _CHAMBER:
            return self._chamber_press.release(ctx)
        return False

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if event.pressed:
            return False
        return self._chamber_press.release(ctx)

    def append_message(self, value: str, source: str = "") -> None:
        key = f"{source}:{value}"
        if key == self._message_key:
            return
        self._message_key = key
        entry = f"{source}: {value}" if source else value
        self._message_lines.extend(wrap_lines(entry, 38))
        self._message_lines = self._message_lines[-32:]
        self._redraw_message = True

    def show_message(self, value: str, source: str = "") -> None:
        self.append_message(value, source)
        if self._redraw_message:
            self._draw_message()
            self._redraw_message = False

    def _draw_message(self) -> None:
        self.panel.send(visibility("exp0", 0))
        fill(
            self.panel,
            _MESSAGE_X,
            _MESSAGE_Y,
            _MESSAGE_W,
            _MESSAGE_H,
            _MESSAGE_BG,
        )
        for index, line in enumerate(self._message_lines[-8:]):
            text(
                self.panel,
                _MESSAGE_X + 6,
                _MESSAGE_Y + 5 + index * 19,
                _MESSAGE_W - 12,
                20,
                line,
                _MESSAGE_TEXT,
                _MESSAGE_BG,
            )

    def clear_message(self) -> None:
        if not self._message_key and not self._message_lines:
            return
        self._message_key = ""
        self._message_lines = []
        self._redraw_message = False
        fill(
            self.panel,
            _MESSAGE_X,
            _MESSAGE_Y,
            _MESSAGE_W,
            _MESSAGE_H,
            _MESSAGE_BG,
        )
        self.panel.send(visibility("exp0", 1))

    def update(self) -> None:
        state = self.state
        self.writer.text(PRINT_FILENAME, state.filename or "-")
        elapsed = format_duration_compact(state.print_duration)
        total_seconds = state.estimated_total or state.total_duration
        total = format_duration_compact(total_seconds)
        self.writer.text(PRINT_REMAINING, f"{elapsed}/{total}")
        speed = state.print_speed / 60.0 * state.print_speed_factor
        self.writer.text(PRINT_SPEED, f"{int(round(speed))}mm/s")
        self._set_heater_pair(
            PRINT_NOZZLE_TEMP,
            PRINT_NOZZLE_TARGET,
            "extruder_temp",
            "extru_target",
            state.extruder.temperature,
            state.extruder.target,
            "extruder",
        )
        self._set_heater_pair(
            PRINT_BED_TEMP,
            PRINT_BED_TARGET,
            "hot_bed_temp",
            "bed_target",
            state.bed.temperature,
            state.bed.target,
            "bed",
        )
        mode, names = state.chamber_display_mode()
        if mode == "heater" and state.chamber is not None:
            self._set_heater_pair(
                PRINT_CHAMBER_TEMP,
                PRINT_CHAMBER_TARGET,
                "chamber_temp",
                "chamber_target",
                state.chamber.temperature,
                state.chamber.target,
                "chamber",
            )
        elif mode == "sensors" and names:
            self._set_sensor_pair(names)
        else:
            for obj in (PRINT_CHAMBER_TEMP, "chamber_temp"):
                self.writer.text(obj, "X/")
                self.writer.color(obj, OFF)
            for obj in (PRINT_CHAMBER_TARGET, "chamber_target"):
                self.writer.text(obj, "X")
                self.writer.color(obj, OFF)
        percent = int(round(max(0.0, min(100.0, state.progress))))
        self.writer.text(PRINT_PERCENT, f"{percent}%")
        self.writer.value(PRINT_PROGRESS, percent)
        layer_text = (
            f"{state.layer_current}/{state.layer_total}"
            if state.layer_total
            else ""
        )
        if layer_text != self._layer_text:
            fill(self.panel, _LAYER_X, 208, _LAYER_W, 20, self._layer_bg)
            if layer_text:
                text(
                    self.panel,
                    _LAYER_X,
                    208,
                    _LAYER_W,
                    20,
                    layer_text,
                    _MESSAGE_TEXT,
                    self._layer_bg,
                )
            self._layer_text = layer_text
        if self._redraw_message:
            self._draw_message()
            self._redraw_message = False

    def _set_sensor_pair(self, names: list[str]) -> None:
        temp_range = self.state.temp_ranges.get("chamber", (0.0, 100.0))
        values = [self.state.temp_sensors.get(name) for name in names]
        groups = (
            ((PRINT_CHAMBER_TEMP, "chamber_temp"), values[0] if values else None),
            (
                (PRINT_CHAMBER_TARGET, "chamber_target"),
                values[1] if len(values) > 1 else None,
            ),
        )
        for objs, value in groups:
            if value is None:
                text_value = ""
                color = OFF
            else:
                text_value = str(int(round(value)))
                color = heat_color(value, temp_range)
            for obj in objs:
                self.writer.text(obj, text_value)
                self.writer.color(obj, color)

    def _set_heater_pair(
        self,
        temp_obj: str,
        target_obj: str,
        alt_temp_obj: str,
        alt_target_obj: str,
        temperature: float,
        target: float,
        range_key: str,
    ) -> None:
        temp_text = f"{int(round(temperature))}/"
        target_text = str(int(round(target)))
        temp_range = self.state.temp_ranges.get(range_key, (0.0, 300.0))
        temp_pco = heat_color(temperature, temp_range)
        target_pco = target_color(temperature, target)
        for obj in (temp_obj, alt_temp_obj):
            self.writer.text(obj, temp_text)
            self.writer.color(obj, temp_pco)
        for obj in (target_obj, alt_target_obj):
            self.writer.text(obj, target_text)
            self.writer.color(obj, target_pco)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == _NOZZLE:
            open_temperature_keypad(
                self.panel, self.state, ctx, "extruder", "extruder", "Nozzle"
            )
            return True
        if widget == _BED:
            open_temperature_keypad(
                self.panel, self.state, ctx, "heater_bed", "bed", "Bed"
            )
            return True
        if widget == _CHAMBER:
            self._chamber_press.start(ctx)
            return True
        if widget == _FAN_LED:
            ctx.show_page(Page.FAN_LED)
            return True
        if widget == _WIFI:
            ctx.show_page(Page.WIFI_DIALOG)
            return True
        if widget == _PAUSE_RESUME:
            ctx.run_gcode(
                "PAUSE" if self.state.print_state == "printing" else "RESUME"
            )
            return True
        if widget == _STOP:
            ctx.show_page(Page.IF_STOP)
            return True
        if widget == 5:
            ctx.show_page(Page.OPERATE)
            return True
        if widget == 7:
            ctx.show_page(
                Page.PAUSE_TIP
                if self.state.print_state == "printing"
                else Page.PRINT_FILAMENT
            )
            return True
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        controls = {
            _NOZZLE: ("extruder", "extruder"),
            _BED: ("heater_bed", "bed"),
            _CHAMBER: ("chamber_temp", "chamber"),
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
