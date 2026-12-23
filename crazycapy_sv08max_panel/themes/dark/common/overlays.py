"""Dark palette for Klipper/Moonraker message and prompt overlays."""

from ....theme import rgb565
from ....ui.overlay_style import OverlaySeverityStyle, OverlayStyle
from .style import (
    ACCENT,
    BG,
    BUTTON_BG,
    PANEL,
    STOP_BORDER,
    TEXT,
    WARNING,
)

INFO_PANEL = rgb565(14, 52, 64)
WARNING_PANEL = rgb565(60, 44, 18)
ERROR_PANEL = rgb565(68, 24, 30)
WARNING_BODY = rgb565(27, 24, 17)
ERROR_BODY = rgb565(29, 16, 19)

INFO_MODAL = OverlaySeverityStyle(
    accent=ACCENT,
    panel=INFO_PANEL,
    border=ACCENT,
    body=BG,
)
WARNING_MODAL = OverlaySeverityStyle(
    accent=WARNING,
    panel=WARNING_PANEL,
    border=WARNING,
    body=WARNING_BODY,
)
ERROR_MODAL = OverlaySeverityStyle(
    accent=STOP_BORDER,
    panel=ERROR_PANEL,
    border=STOP_BORDER,
    body=ERROR_BODY,
)

OVERLAY_STYLE = OverlayStyle(
    bg=BG,
    panel=PANEL,
    button=BUTTON_BG,
    text=TEXT,
    info=ACCENT,
    warning=WARNING,
    error=STOP_BORDER,
    accent=ACCENT,
    compact_canvas=True,
    inline_toast=True,
    info_modal=INFO_MODAL,
    warning_modal=WARNING_MODAL,
    error_modal=ERROR_MODAL,
)
