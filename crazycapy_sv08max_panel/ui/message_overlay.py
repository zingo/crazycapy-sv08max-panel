"""Info page and full-screen dialogs for Moonraker/Klipper messages."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ..messages import ERROR, INFO, Message
from ..panel.protocol import page as page_command
from ..panel.protocol import raw, text_lines, visibility
from ..panel.serial import Panel
from ..theme import rgb565
from .draw import fill, text, wrap_lines

_BG = rgb565(20, 24, 32)
_PANEL = rgb565(38, 44, 56)
_BUTTON = rgb565(47, 57, 72)
_TEXT = rgb565(236, 239, 244)
_INFO = rgb565(0, 247, 255)
_WARNING = rgb565(255, 180, 60)
_ERROR = rgb565(255, 70, 70)


class MessageOverlay:
    def __init__(self, panel: Panel) -> None:
        self.panel = panel
        self.active = False
        self.modal = False
        self.revision = -1
        self._message: Optional[Message] = None
        self._pages: List[List[str]] = []
        self._page = 0
        self._buttons: List[Tuple[int, int, int, int, str]] = []

    def draw(self, message: Message) -> None:
        if message.revision != self.revision:
            self._page = 0
        self._message = message
        self.revision = message.revision
        display_text = (
            f"{message.source}: {message.text}" if message.source else message.text
        )
        lines = wrap_lines(display_text, 34)
        if len(display_text) <= 200 and len(lines) <= 5:
            self._draw_info(message, lines)
        else:
            self.panel.send(page_command(1))
            self.panel.send(visibility("t0", 0))
            self.panel.send(raw("sendxy=1"))
            lines = wrap_lines(message.text, 58)
            page_size = 7
            self._pages = [
                lines[index : index + page_size]
                for index in range(0, len(lines), page_size)
            ] or [[]]
            self._page = min(self._page, len(self._pages) - 1)
            self._draw_modal(message)
        self.active = True

    def clear(self) -> None:
        self.active = False
        self.modal = False
        self._message = None
        self._pages = []
        self._page = 0
        self._buttons = []

    def handle_touch(self, x: int, y: int) -> bool:
        if not self.active:
            return False
        for left, top, width, height, action in self._buttons:
            if left <= x < left + width and top <= y < top + height:
                if action == "dismiss":
                    return True
                if action == "next":
                    self._page = min(self._page + 1, len(self._pages) - 1)
                elif action == "back":
                    self._page = max(0, self._page - 1)
                if self._message is not None:
                    self._draw_modal(self._message)
                return False
        return True

    def _draw_info(self, message: Message, lines: List[str]) -> None:
        self.panel.send(page_command(5))
        self.panel.send(visibility("b0", 1))
        self.panel.send(raw("sendxy=1"))
        self.panel.send(text_lines("t0", lines))
        self.modal = False
        self._pages = []
        self._buttons = []

    def _draw_modal(self, message: Message) -> None:
        if message.severity == INFO:
            color, label = _INFO, "INFO"
        elif message.severity == ERROR:
            color, label = _ERROR, "ERROR"
        else:
            color, label = _WARNING, "WARNING"
        title = f"{label}: {message.source}" if message.source else label
        fill(self.panel, 0, 0, 480, 272, _BG)
        fill(self.panel, 8, 8, 464, 36, _PANEL)
        text(self.panel, 16, 13, 448, 26, title, color, _PANEL)
        lines = self._pages[self._page]
        y = 54
        for line in lines:
            text(self.panel, 16, y, 448, 20, line, _TEXT, _BG)
            y += 19
        if len(self._pages) > 1:
            text(
                self.panel, 16, 200, 448, 18,
                f"{self._page + 1}/{len(self._pages)}", color, _BG
            )

        self._buttons.clear()
        if len(self._pages) > 1:
            self._button(8, 232, 110, 32, "PREV", "back")
            self._button(126, 232, 110, 32, "NEXT", "next")
            self._button(340, 232, 132, 32, "OK", "dismiss")
        else:
            self._button(180, 232, 120, 32, "OK", "dismiss")
        self.modal = True

    def _button(
        self, x: int, y: int, width: int, height: int, label: str, action: str
    ) -> None:
        fill(self.panel, x, y, width, height, _BUTTON)
        text(self.panel, x + 8, y + 6, width - 16, 20, label, _TEXT, _BUTTON)
        self._buttons.append((x, y, width, height, action))
