"""Compatibility-mode temperature keypad page."""

from __future__ import annotations

from ..compat.sv08max.objects import KEYPAD_LABEL, KEYPAD_RANGE, KEYPAD_SHOW
from ..compat.sv08max.pages import KeypadWidget, Page
from ..moonraker.state import PrinterState
from ..panel.protocol import text
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext


def open_temperature_keypad(
    panel: Panel,
    state: PrinterState,
    ctx: ScreenContext,
    heater: str,
    range_key: str,
    label: str,
) -> None:
    if heater == "extruder":
        target = state.extruder.target
    elif heater == "heater_bed":
        target = state.bed.target
    elif state.chamber is not None:
        target = state.chamber.target
    else:
        ctx.show_page(Page.CHAMBER_TIP)
        return
    low, high = state.temp_ranges.get(range_key, (0.0, 300.0))
    ctx.show_page(Page.TEMP_KEYPAD)
    panel.send(text(KEYPAD_SHOW, str(int(round(target)))))
    panel.send(text(KEYPAD_LABEL, f"Set temp: {label} "))
    panel.send(text(KEYPAD_RANGE, f"{int(round(low))}-{int(round(high))}"))


class KeypadScreen(BaseScreen):
    page = Page.TEMP_KEYPAD

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == KeypadWidget.BACK:
            ctx.return_page()
            return True
        return False
