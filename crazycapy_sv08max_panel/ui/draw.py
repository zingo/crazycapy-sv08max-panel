"""Small drawing helpers for self-rendered TFT overlays."""

from __future__ import annotations

from typing import List

from ..panel.protocol import raw
from ..panel.serial import Panel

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


def text(
    panel: Panel, x: int, y: int, w: int, h: int, value: str,
    color: int, bg: int
) -> None:
    safe = clean_text(value).replace("\\", "/").replace('"', "'")
    panel.send(raw(f'xstr {x},{y},{w},{h},2,{color},{bg},0,1,1,"{safe}"'))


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
