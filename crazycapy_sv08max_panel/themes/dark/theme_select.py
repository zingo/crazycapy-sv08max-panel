"""Dark palette override for the shared theme selection page."""

from __future__ import annotations

from ...screens.theme_select import (
    ThemeSelectPalette,
)
from ...screens.theme_select import (
    ThemeSelectScreen as StockThemeSelectScreen,
)
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    MUTED,
    PANEL,
    TEXT,
)

DARK_PALETTE = ThemeSelectPalette(
    bg=BG,
    border=BORDER,
    text=TEXT,
    muted=MUTED,
    accent=ACCENT,
    button=BUTTON_BG,
    row=PANEL,
    row_selected=BUTTON_ACTIVE,
)


class ThemeSelectScreen(StockThemeSelectScreen):
    palette = DARK_PALETTE
