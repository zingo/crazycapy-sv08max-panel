"""Dark canvas stopping-progress page."""

from __future__ import annotations

from ...compat.sv08max.pages import Page
from .common.dialogs import StatusScreen
from .common.style import WARNING


class StoppingScreen(StatusScreen):
    page = Page.STOPPING
    title = "STOPPING PRINT"
    message = "Stopping, please wait..."
    accent = WARNING
