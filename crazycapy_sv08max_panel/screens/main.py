"""Compatibility-mode main page: drive the stock TFT objects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from ..compat.sv08max.objects import (
    BED_TARGET,
    BED_TEMP,
    CHAMBER_TARGET,
    CHAMBER_TEMP,
    NOZZLE_TARGET,
    NOZZLE_TEMP,
    TEMP_GRAPH,
)
from ..compat.sv08max.pages import MainWidget, Page
from ..config import UiConfig
from ..moonraker.state import Heater, PrinterState, clamp_temperature
from ..panel.protocol import TouchEvent, add
from ..panel.serial import Panel
from ..theme import OFF, heat_color, target_color
from .base import ScreenContext
from .keypad import open_chamber_action, open_temperature_keypad
from .placeholders import not_implemented
from .press import LongPress
from .widgets import TftWriter


@dataclass(frozen=True)
class TempControl:
    heater: str
    range_key: str
    label: str


_TEMP_CONTROLS: Dict[int, TempControl] = {
    MainWidget.NOZZLE_TEMP: TempControl("extruder", "extruder", "Nozzle"),
    MainWidget.BED_TEMP: TempControl("heater_bed", "bed", "Bed"),
    MainWidget.CHAMBER_TEMP: TempControl("chamber_temp", "chamber", "Chamber"),
}


class MainScreen:
    page = Page.MAIN

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        ui: UiConfig,
        display_page: int = Page.MAIN.value,
    ) -> None:
        self.panel = panel
        self.state = state
        self.ui = ui
        self.display_page = Page.MAIN.value
        self.writer = TftWriter(panel)
        self._graph: Dict[int, int] = {}
        self._chamber_press = LongPress(
            self._long_chamber, self._short_chamber
        )

    def reset(self) -> None:
        self.writer.reset()
        self._graph.clear()
        self._chamber_press.cancel()

    def _long_chamber(self, ctx: ScreenContext) -> None:
        ctx.show_page(Page.TEMP_SETUP)

    def _short_chamber(self, ctx: ScreenContext) -> None:
        open_chamber_action(self.panel, self.state, ctx)

    def handle_component_release(
        self, widget: int, ctx: ScreenContext
    ) -> bool:
        if widget == MainWidget.CHAMBER_TEMP:
            return self._chamber_press.release(ctx)
        return False

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if event.pressed:
            return False
        return self._chamber_press.release(ctx)

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == MainWidget.CHAMBER_TEMP:
            self._chamber_press.start(ctx)
            return True
        control = _TEMP_CONTROLS.get(widget)
        if control is not None:
            open_temperature_keypad(
                self.panel,
                self.state,
                ctx,
                control.heater,
                control.range_key,
                control.label,
            )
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
        value = clamp_temperature(
            max(0, value), self.state.temp_ranges, control.range_key
        )
        ctx.run_gcode(
            f"SET_HEATER_TEMPERATURE HEATER={control.heater} TARGET={value}"
        )
        ctx.show_page(Page.MAIN)
        return True

    def update(self) -> None:
        state = self.state
        self._set_heater(NOZZLE_TEMP, NOZZLE_TARGET, state.extruder)
        self._set_heater(BED_TEMP, BED_TARGET, state.bed)

        mode, names = state.chamber_display_mode()
        if mode == "heater" and state.chamber is not None:
            self._set_heater(CHAMBER_TEMP, CHAMBER_TARGET, state.chamber)
        elif mode == "sensors" and names:
            self._set_sensors(CHAMBER_TEMP, CHAMBER_TARGET, names)
        else:
            self.writer.text(CHAMBER_TEMP, "X/")
            self.writer.text(CHAMBER_TARGET, "X")
            self.writer.color(CHAMBER_TEMP, OFF)
            self.writer.color(CHAMBER_TARGET, OFF)

        for channel, temperature in (
            (0, state.extruder.temperature),
            (1, state.bed.temperature),
        ):
            value = _graph_value(temperature)
            if self._graph.get(channel) == value:
                continue
            if self.panel.send(add(TEMP_GRAPH, channel, value)):
                self._graph[channel] = value

    def _set_sensors(
        self, temp_obj: str, target_obj: str, names: list[str]
    ) -> None:
        temp_range = self.state.temp_ranges.get("chamber", (0.0, 100.0))
        values = [self.state.temp_sensors.get(name) for name in names]
        for obj, value in zip((temp_obj, target_obj), values):
            if value is None:
                self.writer.text(obj, "--")
                self.writer.color(obj, OFF)
            else:
                self.writer.text(obj, str(_round(value)))
                self.writer.color(obj, heat_color(value, temp_range))

    def _set_heater(
        self,
        temp_obj: str,
        target_obj: str,
        heater: Heater,
    ) -> None:
        self.writer.text(temp_obj, f"{_round(heater.temperature)}/")
        if heater.target > 0:
            power = int(round(max(0.0, min(1.0, heater.power)) * 100))
            target_text = f"{_round(heater.target)} {power}%"
        else:
            target_text = str(_round(heater.target))
        self.writer.text(target_obj, target_text)
        self.writer.color(
            target_obj, target_color(heater.temperature, heater.target)
        )


def _round(value: float) -> int:
    return int(round(value))


def _graph_value(temperature: float) -> int:
    value = int(round((temperature + 15.0) * (255.0 / 315.0)))
    return max(0, min(255, value))
