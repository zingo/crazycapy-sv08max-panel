"""Consistent feedback for stock buttons that are not wired yet."""

from __future__ import annotations

from ..moonraker.state import PrinterState


def not_implemented(state: PrinterState, feature: str) -> None:
    state.messages.info(f"{feature} is not implemented yet", "Panel", timeout=5.0)
