"""Compatibility-mode temperature keypad page."""

from __future__ import annotations

from typing import Dict, List, Tuple

from ..compat.sv08max.objects import KEYPAD_LABEL, KEYPAD_RANGE, KEYPAD_SHOW
from ..compat.sv08max.pages import KeypadWidget, Page
from ..moonraker.state import PrinterState, clamp_temperature
from ..panel.protocol import text
from ..panel.serial import Panel
from .base import BaseScreen, ScreenContext

MATERIAL_ORDER = ("PLA", "PETG", "ABS", "ASA", "TPU")
DEFAULT_NOZZLE_PRESETS: Dict[str, int] = {
    "PLA": 220,
    "PETG": 235,
    "ABS": 250,
    "ASA": 250,
    "TPU": 235,
}
DEFAULT_CHAMBER_PRESETS: Dict[str, int] = {
    "PLA": 25,
    "PETG": 35,
    "ABS": 55,
    "ASA": 55,
    "TPU": 27,
}
BED_PLATE_PRESETS: Tuple[Tuple[str, int], ...] = (
    ("COOL", 35),
    ("NORMAL", 60),
)


def keypad_presets(
    state: PrinterState, heater: str, range_key: str
) -> List[Tuple[str, int]]:
    if heater == "heater_bed":
        presets = list(BED_PLATE_PRESETS)
    elif heater == "extruder":
        presets = [
            (name, DEFAULT_NOZZLE_PRESETS[name])
            for name in MATERIAL_ORDER
            if name in DEFAULT_NOZZLE_PRESETS
        ]
    else:
        values = {**DEFAULT_CHAMBER_PRESETS, **state.chamber_presets}
        presets = [(name, values[name]) for name in MATERIAL_ORDER if name in values]
    return [
        (
            label,
            clamp_temperature(value, state.temp_ranges, range_key),
        )
        for label, value in presets
    ]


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
    ctx.set_keypad_target(heater, range_key, label)
    ctx.show_page(Page.TEMP_KEYPAD)
    if getattr(ctx, "keypad_uses_stock_objects", True):
        panel.send(text(KEYPAD_SHOW, str(int(round(target)))))
        panel.send(text(KEYPAD_LABEL, f"Set temp: {label} "))
        panel.send(text(KEYPAD_RANGE, f"{int(round(low))}-{int(round(high))}"))


def open_chamber_action(
    panel: Panel,
    state: PrinterState,
    ctx: ScreenContext,
) -> None:
    mode, _names = state.chamber_display_mode()
    if mode == "heater":
        open_temperature_keypad(
            panel, state, ctx, "chamber_temp", "chamber", "Chamber"
        )
    elif state.has_chamber():
        ctx.show_page(Page.TEMP_SETUP)
    else:
        ctx.show_page(Page.CHAMBER_TIP)


class KeypadScreen(BaseScreen):
    page = Page.TEMP_KEYPAD

    def __init__(
        self,
        state: PrinterState,
        panel: Panel | None = None,
        display_page: int | None = None,
    ) -> None:
        self.state = state
        self.heater = "extruder"
        self.range_key = "extruder"
        self.label = "Nozzle"

    def configure(self, heater: str, range_key: str, label: str) -> None:
        self.heater = heater
        self.range_key = range_key
        self.label = label

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == KeypadWidget.BACK:
            ctx.return_page()
            return True
        return False

    def handle_slider(
        self, widget: int, value: int, ctx: ScreenContext
    ) -> bool:
        value = clamp_temperature(
            max(0, value), self.state.temp_ranges, self.range_key
        )
        ctx.run_gcode(
            f"SET_HEATER_TEMPERATURE HEATER={self.heater} TARGET={value}"
        )
        ctx.return_page()
        return True
