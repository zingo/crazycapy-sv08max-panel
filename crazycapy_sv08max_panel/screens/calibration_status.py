"""Compatibility-mode calibration/saving status pages."""

from __future__ import annotations

from ..compat.sv08max.pages import Page
from ..panel.serial import Panel
from .base import BaseScreen


class _StockStatusPage(BaseScreen):
    def __init__(
        self, panel: Panel | None = None, display_page: int | None = None
    ) -> None:
        pass


class AutoLevelingScreen(_StockStatusPage):
    page = Page.AUTO_LEVELING


class VibrationCalibratingScreen(_StockStatusPage):
    page = Page.VIBRATION_CALIBRATING


class PidCalibratingScreen(_StockStatusPage):
    page = Page.PID_CALIBRATING


class SavingScreen(_StockStatusPage):
    page = Page.SAVING
