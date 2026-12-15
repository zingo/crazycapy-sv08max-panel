"""Small display formatters for dashboard values."""

from __future__ import annotations

import re

_LAYER_MESSAGE = re.compile(r"^\s*Layer\s+\d+\s*/\s*\d+", re.IGNORECASE)


def format_duration(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, sec = divmod(rem, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {sec:02d}s"
    return f"{sec}s"


def format_remaining(total: float, elapsed: float) -> str:
    return format_duration(max(0.0, total - elapsed))


def format_filament(length_mm: float) -> str:
    if length_mm >= 1000.0:
        return f"{length_mm / 1000.0:.1f} m"
    return f"{max(0.0, length_mm):.0f} mm"


def format_duration_compact(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, sec = divmod(rem, 60)
    if hours:
        return f"{hours}h{minutes:02d}m"
    if minutes:
        return f"{minutes}m"
    return f"{sec}s"



def is_layer_message(text: str) -> bool:
    return bool(_LAYER_MESSAGE.match(text))
