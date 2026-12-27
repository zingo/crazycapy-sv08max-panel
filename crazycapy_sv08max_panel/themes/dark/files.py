"""Dark palette override for the shared G-code file selector."""

from __future__ import annotations

from ...screens.files import FilesPalette
from ...screens.files import FilesScreen as StockFilesScreen
from ...theme import rgb565
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    MUTED,
    PANEL,
    STOP_BG,
    STOP_BORDER,
    TEXT,
)

DARK_PALETTE = FilesPalette(
    bg=BG,
    panel=PANEL,
    card=rgb565(18, 33, 39),
    border=BORDER,
    accent=ACCENT,
    text=TEXT,
    muted=MUTED,
    button=BUTTON_BG,
    button_active=BUTTON_ACTIVE,
    danger_bg=STOP_BG,
    danger_border=STOP_BORDER,
)


class FilesScreen(StockFilesScreen):
    palette = DARK_PALETTE
