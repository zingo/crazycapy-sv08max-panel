"""Local state simulation for dry-run mode."""

from __future__ import annotations

import re

from .moonraker.state import PrinterState

_Z_ADJUST = re.compile(r"Z_ADJUST=([+-]?\d+(?:\.\d+)?)")
_M220 = re.compile(r"M220\s+S(\d+(?:\.\d+)?)")
_M221 = re.compile(r"M221\s+S(\d+(?:\.\d+)?)")


def apply_dry_gcode(state: PrinterState, script: str) -> bool:
    match = _Z_ADJUST.search(script)
    if match is not None:
        state.z_offset += float(match.group(1))
        return True
    match = _M220.search(script)
    if match is not None:
        state.print_speed_factor = float(match.group(1)) / 100.0
        return True
    match = _M221.search(script)
    if match is not None:
        state.flow_factor = float(match.group(1)) / 100.0
        return True
    return False
