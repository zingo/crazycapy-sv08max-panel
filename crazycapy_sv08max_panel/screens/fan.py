"""Compatibility-mode fan/LED page."""

from __future__ import annotations

from ..compat.sv08max.objects import (
    FAN_LABEL,
    FAN_LIGHT_ICON,
    FAN_SPEED_BAR,
    FAN_SPEED_VALUE,
)
from ..compat.sv08max.pages import FanWidget, Page
from ..moonraker.state import PrinterState
from ..panel.serial import Panel
from .base import ScreenContext
from .placeholders import not_implemented
from .widgets import TftWriter


def fan_label(name: str | None) -> str:
    if not name:
        return ""
    if name == "fan":
        return "Nozzle Fan"
    return name.removeprefix("fan_generic ")


class FanScreen:
    page = Page.FAN_LED

    def __init__(self, panel: Panel, state: PrinterState) -> None:
        self.state = state
        self.writer = TftWriter(panel)

    def reset(self) -> None:
        self.writer.reset()

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == FanWidget.CLOSE:
            ctx.return_page()
            return True
        if widget == FanWidget.SWITCH:
            self._toggle_light(ctx)
            return True
        if widget == FanWidget.MENU_MAIN:
            ctx.show_page(Page.MAIN)
            return True
        if widget == FanWidget.MENU_TOOLS:
            ctx.show_page(Page.MOVE)
            return True
        if widget == FanWidget.MENU_FILES:
            not_implemented(self.state, "File selection")
            return True
        if widget == FanWidget.MENU_SETTINGS:
            ctx.show_page(Page.SYSTEM)
            return True
        return False

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        fan = self.fan_for_widget(widget)
        if fan is None:
            return True
        percent = max(0, min(100, value))
        if fan == "fan":
            ctx.run_gcode(f"M106 S{int(round(percent * 255.0 / 100.0))}")
        else:
            name = fan.removeprefix("fan_generic ")
            ctx.run_gcode(
                f"SET_FAN_SPEED FAN={name} SPEED={percent / 100.0:.2f}"
            )
        return True

    def fan_for_widget(self, widget: int) -> str | None:
        if 0 <= widget < len(self.state.fan_objects):
            return self.state.fan_objects[widget]
        return None

    def update(self) -> None:
        for index in range(4):
            obj = self.fan_for_widget(index)
            self.writer.text(f"{FAN_LABEL}{index}", fan_label(obj))
            speed = self.state.fans.get(obj, 0.0) if obj else 0.0
            value = int(round(max(0.0, min(1.0, speed)) * 100))
            self.writer.value(f"{FAN_SPEED_BAR}{index}", value)
            self.writer.value(f"{FAN_SPEED_VALUE}{index}", value)
        self._set_light(self.state.lights_on)

    def _toggle_light(self, ctx: ScreenContext) -> None:
        led = self.state.led_object
        if led is None:
            return
        value = 0 if self.state.lights_on else 1
        name = led.removeprefix("led ")
        ctx.run_gcode(f"SET_LED LED={name} WHITE={value} SYNC=0 TRANSMIT=1")

    def _set_light(self, on: bool) -> None:
        picc, picc2 = (95, 98) if on else (98, 95)
        self.writer.picture(FAN_LIGHT_ICON, picc)
        self.writer.picture2(FAN_LIGHT_ICON, picc2)
