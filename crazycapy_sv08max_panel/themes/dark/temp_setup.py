"""Dark palette override for the shared temperature setup page."""

from __future__ import annotations

from ...screens.temp_setup import (
    TempSetupPalette,
)
from ...screens.temp_setup import (
    TempSetupScreen as StockTempSetupScreen,
)
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    MUTED,
    PANEL,
    PANEL_DARK,
    TEXT,
)

DARK_PALETTE = TempSetupPalette(
    bg=BG,
    panel=PANEL,
    border=BORDER,
    text=TEXT,
    muted=MUTED,
    accent=ACCENT,
    button=BUTTON_BG,
    row=PANEL,
    row_selected=BUTTON_ACTIVE,
    badge=PANEL_DARK,
)


class TempSetupScreen(StockTempSetupScreen):
    palette = DARK_PALETTE
