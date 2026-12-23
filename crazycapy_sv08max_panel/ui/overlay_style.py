"""Palette and rendering mode for message/prompt overlays."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..messages import ERROR, INFO
from ..panel.serial import Panel
from ..theme import rgb565
from .draw import fill, text


@dataclass(frozen=True)
class OverlaySeverityStyle:
    accent: int
    panel: int
    border: int
    body: int
    border_width: int = 2


@dataclass(frozen=True)
class OverlayStyle:
    bg: int
    panel: int
    button: int
    text: int
    info: int
    warning: int
    error: int
    accent: int
    compact_canvas: bool = False
    inline_toast: bool = False
    info_modal: Optional[OverlaySeverityStyle] = None
    warning_modal: Optional[OverlaySeverityStyle] = None
    error_modal: Optional[OverlaySeverityStyle] = None


STOCK_OVERLAY_STYLE = OverlayStyle(
    bg=rgb565(20, 24, 32),
    panel=rgb565(38, 44, 56),
    button=rgb565(47, 57, 72),
    text=rgb565(236, 239, 244),
    info=rgb565(0, 247, 255),
    warning=rgb565(255, 180, 60),
    error=rgb565(255, 70, 70),
    accent=rgb565(0, 247, 255),
    compact_canvas=True,
    inline_toast=True,
)

DEFAULT_OVERLAY_STYLE = STOCK_OVERLAY_STYLE


def overlay_severity_style(style: OverlayStyle, severity: str) -> OverlaySeverityStyle:
    if severity == INFO:
        explicit, accent = style.info_modal, style.info
    elif severity == ERROR:
        explicit, accent = style.error_modal, style.error
    else:
        explicit, accent = style.warning_modal, style.warning
    if explicit is not None:
        return explicit
    return OverlaySeverityStyle(
        accent=accent,
        panel=style.panel,
        border=accent,
        body=style.bg,
    )


def draw_overlay_border(
    panel: Panel,
    x: int,
    y: int,
    width: int,
    height: int,
    color: int,
    thickness: int = 1,
) -> None:
    thickness = max(1, thickness)
    fill(panel, x, y, width, thickness, color)
    fill(panel, x, y + height - thickness, width, thickness, color)
    fill(
        panel,
        x,
        y + thickness,
        thickness,
        height - thickness * 2,
        color,
    )
    fill(
        panel,
        x + width - thickness,
        y + thickness,
        thickness,
        height - thickness * 2,
        color,
    )


def draw_overlay_button(
    panel: Panel,
    style: OverlayStyle,
    x: int,
    y: int,
    width: int,
    height: int,
    label: str,
    pad_x: int = 8,
) -> None:
    fill(panel, x, y, width, height, style.button)
    text(
        panel,
        x + pad_x,
        y + 6,
        width - pad_x * 2,
        20,
        label,
        style.text,
        style.button,
    )
