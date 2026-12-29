"""Small drawing helpers for self-rendered TFT overlays."""

from __future__ import annotations

from typing import List, Tuple

from ..panel.protocol import raw
from ..panel.serial import Panel

BACK_RECT = (8, 10, 70, 28)
SIDEBAR_BACK_RECT = (64, 8, 66, 26)

_EMOJI = {
    "✅": "OK",
    "⚠️": "!",
    "⚠": "!",
    "🚫": "X",
    "❌": "X",
    "⏳": "...",
    "🔥": "HEAT",
    "📍": "START",
    "🌀": "FAN",
    "📄": "PAPER",
    "⏰": "TIMER",
    "🤪": "?",
    "👮‍♂️": "!",
    "🧹": "CLEAN",
    "🛑": "STOP",
    "💥": "ERR",
    "º": " deg",
    "°": " deg",
}


def clean_text(value: str) -> str:
    for source, target in _EMOJI.items():
        value = value.replace(source, target)
    return value.encode("ascii", "replace").decode("ascii")


def fill(panel: Panel, x: int, y: int, w: int, h: int, color: int) -> None:
    panel.send(raw(f"fill {x},{y},{w},{h},{color}"))


def line(
    panel: Panel, x1: int, y1: int, x2: int, y2: int, color: int
) -> None:
    panel.send(raw(f"line {x1},{y1},{x2},{y2},{color}"))


def circle(panel: Panel, x: int, y: int, r: int, color: int) -> None:
    panel.send(raw(f"cir {x},{y},{r},{color}"))


def filled_circle(panel: Panel, x: int, y: int, r: int, color: int) -> None:
    panel.send(raw(f"cirs {x},{y},{r},{color}"))


def text_font(
    panel: Panel, x: int, y: int, w: int, h: int, value: str,
    color: int, bg: int, font: int = 2, align: int = 0,
    transparent: bool = False,
) -> None:
    safe = clean_text(value).replace("\\", "/").replace('"', "'")
    background = 3 if transparent else 1
    panel.send(
        raw(
            f'xstr {x},{y},{w},{h},{font},{color},{bg},{align},1,{background},"{safe}"'
        )
    )


def text(
    panel: Panel, x: int, y: int, w: int, h: int, value: str,
    color: int, bg: int
) -> None:
    text_font(panel, x, y, w, h, value, color, bg, 2, 0)


def draw_back_button(
    panel: Panel,
    rect: Tuple[int, int, int, int] = BACK_RECT,
    *,
    button: int,
    border: int,
    color: int,
    font: int = 1,
    height: int = 12,
    label: str = "BACK",
) -> None:
    x, y, w, h = rect
    fill(panel, x, y, w, h, button)
    fill(panel, x, y, w, 1, border)
    fill(panel, x, y + h - 1, w, 1, border)
    fill(panel, x, y, 1, h, border)
    fill(panel, x + w - 1, y, 1, h, border)
    text_font(
        panel,
        x + 2,
        y + (h - height) // 2,
        w - 4,
        height,
        label,
        color,
        button,
        font,
        1,
    )


def wrap_lines(value: str, width: int = 54) -> List[str]:
    lines: List[str] = []
    for paragraph in clean_text(value).splitlines():
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        line = ""
        for word in words:
            if len(line) + len(word) + (1 if line else 0) <= width:
                line = f"{line} {word}".strip()
            else:
                if line:
                    lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines
