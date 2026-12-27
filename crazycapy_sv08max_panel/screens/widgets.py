"""Small cached TFT widget writer shared by screens."""

from __future__ import annotations

from typing import Dict, Iterable

from ..panel.protocol import alpha, color, font, number, picture, raw, text, text_lines
from ..panel.serial import Panel


class TftWriter:
    def __init__(self, panel: Panel) -> None:
        self.panel = panel
        self._text: Dict[str, str] = {}
        self._values: Dict[str, int] = {}
        self._colors: Dict[str, int] = {}
        self._alphas: Dict[str, int] = {}
        self._fonts: Dict[str, int] = {}
        self._pictures: Dict[str, int] = {}
        self._pictures2: Dict[str, int] = {}
        self.revision = 0

    def reset(self) -> None:
        self._text.clear()
        self._values.clear()
        self._colors.clear()
        self._alphas.clear()
        self._fonts.clear()
        self._pictures.clear()
        self._pictures2.clear()

    def text(self, obj: str, value: str) -> None:
        if self._text.get(obj) == value:
            return
        if self.panel.send(text(obj, value)):
            self._text[obj] = value
            self.revision += 1

    def lines(self, obj: str, lines: Iterable[str]) -> None:
        values = list(lines)
        cached = "\n".join(values)
        if self._text.get(obj) == cached:
            return
        if self.panel.send(text_lines(obj, values)):
            self._text[obj] = cached
            self.revision += 1

    def value(self, obj: str, value: int) -> None:
        if self._values.get(obj) == value:
            return
        if self.panel.send(number(obj, value)):
            self._values[obj] = value
            self.revision += 1

    def color(self, obj: str, value: int) -> None:
        if self._colors.get(obj) == value:
            return
        if self.panel.send(color(obj, value)):
            self._colors[obj] = value
            self.revision += 1

    def alpha(self, obj: str, value: int) -> None:
        if self._alphas.get(obj) == value:
            return
        if self.panel.send(alpha(obj, value)):
            self._alphas[obj] = value
            self.revision += 1

    def font(self, obj: str, value: int) -> None:
        if self._fonts.get(obj) == value:
            return
        if self.panel.send(font(obj, value)):
            self._fonts[obj] = value
            self.revision += 1

    def picture(self, obj: str, value: int) -> None:
        if self._pictures.get(obj) == value:
            return
        if self.panel.send(picture(obj, value)):
            self._pictures[obj] = value
            self.revision += 1

    def picture2(self, obj: str, value: int) -> None:
        if self._pictures2.get(obj) == value:
            return
        if self.panel.send(raw(f"{obj}.picc2={value}")):
            self._pictures2[obj] = value
            self.revision += 1
