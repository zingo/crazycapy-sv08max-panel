"""Theme metadata: palette remap, base and heat colours."""

from __future__ import annotations

from ...theme import HeatPalette, rgb565
from ..dark.common import overlays as dark_overlays
from ..dark.common import style as dark

BASE = "dark"

COLOR_MAP = {
    dark.BG: rgb565(30, 31, 29),
    dark.PANEL: rgb565(41, 42, 39),
    dark.PANEL_DARK: rgb565(22, 23, 21),
    dark.HEADER: rgb565(50, 51, 47),
    dark.BORDER: rgb565(85, 86, 79),
    dark.TEXT: rgb565(226, 214, 184),
    dark.MUTED: rgb565(154, 150, 138),
    dark.ACCENT: rgb565(255, 90, 31),
    dark.GRID: rgb565(58, 59, 54),
    dark.PLOT_BG: rgb565(20, 21, 19),
    dark.BUTTON_BG: rgb565(52, 53, 48),
    dark.BUTTON_ACTIVE: rgb565(68, 69, 62),
    dark.ICON_MUTED: rgb565(184, 179, 166),
    dark.HEATER_BG: rgb565(32, 33, 30),
    dark.TRACK: rgb565(59, 60, 54),
    dark.STOP_BG: rgb565(138, 43, 18),
    dark.STOP_BORDER: rgb565(255, 90, 31),
    dark.WARNING: rgb565(255, 200, 87),
    dark.NOZZLE_COLOR: rgb565(255, 90, 31),
    dark.BED_COLOR: rgb565(230, 225, 211),
    dark.CHAMBER_COLOR: rgb565(168, 198, 134),
    dark_overlays.INFO_PANEL: rgb565(58, 42, 30),
    dark_overlays.WARNING_PANEL: rgb565(59, 51, 36),
    dark_overlays.ERROR_PANEL: rgb565(59, 30, 23),
    dark_overlays.WARNING_BODY: rgb565(30, 27, 20),
    dark_overlays.ERROR_BODY: rgb565(28, 20, 18),
    rgb565(18, 33, 39): rgb565(35, 36, 32),
}

HEAT_PALETTE = HeatPalette(
    off=rgb565(107, 106, 98),
    target_idle=rgb565(230, 225, 211),
    heating_near=(255, 150, 60),
    heating_far=(230, 60, 30),
    heat_stops=(
        (0.00, (110, 130, 125)),
        (0.25, (168, 198, 134)),
        (0.50, (230, 225, 211)),
        (0.68, (255, 200, 120)),
        (0.85, (255, 90, 31)),
        (1.00, (230, 60, 30)),
    ),
)

PALETTE = {
    "bg": rgb565(30, 31, 29),
    "panel": rgb565(41, 42, 39),
    "panel_dark": rgb565(22, 23, 21),
    "header": rgb565(50, 51, 47),
    "border": rgb565(85, 86, 79),
    "text": rgb565(226, 214, 184),
    "muted": rgb565(154, 150, 138),
    "accent": rgb565(255, 90, 31),
    "grid": rgb565(58, 59, 54),
    "plot_bg": rgb565(20, 21, 19),
    "button_bg": rgb565(52, 53, 48),
    "button_active": rgb565(68, 69, 62),
    "icon_muted": rgb565(184, 179, 166),
    "heater_bg": rgb565(32, 33, 30),
    "track": rgb565(59, 60, 54),
    "stop_bg": rgb565(138, 43, 18),
    "stop_border": rgb565(255, 90, 31),
    "warning": rgb565(255, 200, 87),
    "nozzle": rgb565(255, 90, 31),
    "bed": rgb565(230, 225, 211),
    "chamber": rgb565(168, 198, 134),
}
