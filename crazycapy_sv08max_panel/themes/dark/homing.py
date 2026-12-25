"""Dark canvas homing-progress page."""

from __future__ import annotations

from ...compat.sv08max.pages import Page
from .common.dialogs import StatusScreen
from .common.style import ACCENT


class HomingScreen(StatusScreen):
    page = Page.HOMING
    title = "HOMING"
    message = "Homing, please wait..."
    accent = ACCENT
