"""Shared heater metadata and helpers for dark theme pages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from ....compat.sv08max.pages import Page
from ....moonraker.state import Heater, PrinterState, clamp_temperature
from ....panel.serial import Panel
from ....screens.base import ScreenContext
from ....screens.keypad import open_temperature_keypad
from ....theme import BED_RANGE, CHAMBER_RANGE, EXTRUDER_RANGE
from .style import BED_COLOR, CHAMBER_COLOR, NOZZLE_COLOR


@dataclass(frozen=True)
class HeaterCard:
    key: str
    title: str
    heater: str
    range_key: str
    default_range: Tuple[float, float]
    color: int


HEATERS: Tuple[HeaterCard, ...] = (
    HeaterCard(
        "nozzle",
        "Nozzle",
        "extruder",
        "extruder",
        EXTRUDER_RANGE,
        NOZZLE_COLOR,
    ),
    HeaterCard("bed", "Bed", "heater_bed", "bed", BED_RANGE, BED_COLOR),
    HeaterCard(
        "chamber",
        "Chamber",
        "chamber_temp",
        "chamber",
        CHAMBER_RANGE,
        CHAMBER_COLOR,
    ),
)
HEATER_BY_KEY: Dict[str, HeaterCard] = {card.key: card for card in HEATERS}


def heater_state(state: PrinterState, key: str) -> Optional[Heater]:
    if key == "nozzle":
        return state.extruder
    if key == "bed":
        return state.bed
    return state.chamber


def open_heater_keypad(
    panel: Panel,
    state: PrinterState,
    ctx: ScreenContext,
    key: str,
) -> None:
    card = HEATER_BY_KEY[key]
    open_temperature_keypad(panel, state, ctx, card.heater, card.range_key, card.title)


def set_heater_target(
    state: PrinterState,
    ctx: ScreenContext,
    key: str,
    value: int,
    page: Page | None = None,
) -> None:
    card = HEATER_BY_KEY[key]
    target = clamp_temperature(max(0, value), state.temp_ranges, card.range_key)
    ctx.run_gcode(f"SET_HEATER_TEMPERATURE HEATER={card.heater} TARGET={target}")
    if page is None:
        ctx.return_page()
    else:
        ctx.show_page(page)
