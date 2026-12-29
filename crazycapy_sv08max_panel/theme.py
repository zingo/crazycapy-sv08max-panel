"""RGB565 colours and temperature scales for the TFT."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

RGB = Tuple[int, int, int]


def rgb565(r: int, g: int, b: int) -> int:
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


OFF = rgb565(140, 150, 166)  # heater off / target 0
TARGET_IDLE = rgb565(236, 239, 244)  # target set, but not heating

# Target heating scale: close -> orange, far -> red.
_HEATING_NEAR_RGB: RGB = (255, 140, 0)
_HEATING_FAR_RGB: RGB = (255, 0, 0)

# Blue -> cyan -> green -> dark orange -> near red -> red.
# At a 0-300 °C nozzle range this makes 150 °C dark orange and 200 °C almost red.
_HEAT_STOPS: Tuple[Tuple[float, RGB], ...] = (
    (0.00, (0, 80, 255)),
    (0.20, (0, 200, 255)),
    (0.35, (0, 200, 80)),
    (0.50, (255, 110, 0)),
    (0.67, (255, 35, 0)),
    (0.85, (255, 0, 0)),
    (1.00, (255, 0, 0)),
)

# Per-heater display ranges. Klipper's config has max_temp per heater; these are
# the SV08 Max defaults.
EXTRUDER_RANGE = (0.0, 300.0)
BED_RANGE = (0.0, 100.0)
CHAMBER_RANGE = (0.0, 100.0)


def _lerp(a: int, b: int, t: float) -> int:
    return int(round(a + (b - a) * t))


def _rgb_lerp(a: RGB, b: RGB, t: float) -> RGB:
    return (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t))


@dataclass(frozen=True)
class HeatPalette:
    off: int = OFF
    target_idle: int = TARGET_IDLE
    heating_near: RGB = _HEATING_NEAR_RGB
    heating_far: RGB = _HEATING_FAR_RGB
    heat_stops: Tuple[Tuple[float, RGB], ...] = _HEAT_STOPS


DEFAULT_HEAT_PALETTE = HeatPalette()
_active_heat_palette = DEFAULT_HEAT_PALETTE


def set_heat_palette(palette: Optional[HeatPalette]) -> None:
    global _active_heat_palette
    _active_heat_palette = palette or DEFAULT_HEAT_PALETTE


def get_heat_palette() -> HeatPalette:
    return _active_heat_palette


def heat_rgb(
    temperature: float,
    temp_range: Tuple[float, float],
    palette: Optional[HeatPalette] = None,
) -> RGB:
    active = palette or _active_heat_palette
    stops = active.heat_stops
    low, high = temp_range
    span = max(high - low, 1.0)
    value = max(0.0, min(1.0, (temperature - low) / span))

    for (pos_a, rgb_a), (pos_b, rgb_b) in zip(stops, stops[1:]):
        if value <= pos_b:
            t = (value - pos_a) / max(pos_b - pos_a, 1e-9)
            return _rgb_lerp(rgb_a, rgb_b, max(0.0, min(1.0, t)))
    return stops[-1][1]


def heat_color(
    temperature: float,
    temp_range: Tuple[float, float],
    palette: Optional[HeatPalette] = None,
) -> int:
    return rgb565(*heat_rgb(temperature, temp_range, palette))


def target_color(
    temperature: float,
    target: float,
    tolerance: float = 2.0,
    palette: Optional[HeatPalette] = None,
) -> int:
    active = palette or _active_heat_palette
    if target <= 0:
        return active.off
    delta = target - temperature
    if delta <= tolerance:
        return active.target_idle
    fraction = max(0.0, min(1.0, delta / max(target, 1.0)))
    rgb = _rgb_lerp(active.heating_near, active.heating_far, fraction)
    return rgb565(*rgb)
