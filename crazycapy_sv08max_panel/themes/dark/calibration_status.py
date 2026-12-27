"""Dark canvas calibration and saving status pages."""

from __future__ import annotations

from ...compat.sv08max.pages import Page
from .common.dialogs import StatusScreen
from .common.style import ACCENT


class AutoLevelingScreen(StatusScreen):
    page = Page.AUTO_LEVELING
    title = "CALIBRATION"
    message = "Auto-leveling in progress..."
    accent = ACCENT
    border = ACCENT


class VibrationCalibratingScreen(StatusScreen):
    page = Page.VIBRATION_CALIBRATING
    title = "CALIBRATION"
    message = "Vibration calibration in progress..."
    accent = ACCENT
    border = ACCENT


class PidCalibratingScreen(StatusScreen):
    page = Page.PID_CALIBRATING
    title = "CALIBRATION"
    message = "PID calibration in progress..."
    accent = ACCENT
    border = ACCENT


class SavingScreen(StatusScreen):
    page = Page.SAVING
    title = "SAVING"
    message = "Saving configuration..."
    accent = ACCENT
    border = ACCENT
