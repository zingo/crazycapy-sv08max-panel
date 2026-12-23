"""Info page and full-screen dialogs for Moonraker/Klipper messages."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ..messages import ERROR, INFO, Message
from ..panel.protocol import page as page_command
from ..panel.protocol import raw, text_lines, visibility
from ..panel.serial import Panel
from .draw import fill, text, wrap_lines
from .overlay_style import (
    DEFAULT_OVERLAY_STYLE,
    OverlayStyle,
    draw_overlay_border,
    draw_overlay_button,
    overlay_severity_style,
)

_TOAST_MAX_LINES = 6
_TOAST_WRAP = 52


class MessageOverlay:
    def __init__(
        self,
        panel: Panel,
        style: OverlayStyle = DEFAULT_OVERLAY_STYLE,
        canvas_page: int = 1,
    ) -> None:
        self.panel = panel
        self.style = style
        self.canvas_page = canvas_page
        self.active = False
        self.modal = False
        self.inline = False
        self.revision = -1
        self._message: Optional[Message] = None
        self._pages: List[List[str]] = []
        self._page = 0
        self._buttons: List[Tuple[int, int, int, int, str]] = []

    def can_inline(self, message: Message) -> bool:
        if not self.style.inline_toast or message.persistent:
            return False
        return len(wrap_lines(message.text, _TOAST_WRAP)) <= _TOAST_MAX_LINES

    def draw(self, message: Message, inline: bool = False) -> None:
        if message.revision != self.revision:
            self._page = 0
        self._message = message
        self.revision = message.revision
        self.inline = inline
        if inline:
            self._draw_toast(message)
            self.active = True
            return
        display_text = f"{message.source}: {message.text}" if message.source else message.text
        lines = wrap_lines(display_text, 34)
        if len(display_text) <= 200 and len(lines) <= 5 and not self.style.compact_canvas:
            self._draw_info(message, lines)
        else:
            self.panel.send(page_command(self.canvas_page))
            self.panel.send(visibility("t0", 0))
            self.panel.send(raw("sendxy=1"))
            lines = wrap_lines(message.text, 58)
            page_size = 7
            self._pages = [
                lines[index : index + page_size] for index in range(0, len(lines), page_size)
            ] or [[]]
            self._page = min(self._page, len(self._pages) - 1)
            self._draw_modal(message)
        self.active = True

    def clear(self) -> None:
        self.active = False
        self.modal = False
        self.inline = False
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

    def _draw_toast(self, message: Message) -> None:
        severity = overlay_severity_style(self.style, message.severity)
        lines = wrap_lines(message.text, _TOAST_WRAP)[:_TOAST_MAX_LINES]
        x, w = 8, 464
        h = max(42, 16 + 18 * len(lines))
        y = 264 - h
        fill(self.panel, x, y, w, h, severity.panel)
        draw_overlay_border(
            self.panel,
            x,
            y,
            w,
            h,
            severity.border,
            severity.border_width,
        )
        fill(self.panel, x, y, 4, h, severity.accent)
        text_y = y + (h - 18 * len(lines)) // 2
        for index, line in enumerate(lines):
            text(
                self.panel,
                x + 14,
                text_y + index * 18,
                w - 22,
                16,
                line,
                self.style.text,
                severity.panel,
            )
        self._buttons = []
        self._pages = []
        self._page = 0
        self.modal = False

    def _draw_modal(self, message: Message) -> None:
        severity = overlay_severity_style(self.style, message.severity)
        if message.severity == INFO:
            label = "INFO"
        elif message.severity == ERROR:
            label = "ERROR"
        else:
            label = "WARNING"
        title = f"{label}: {message.source}" if message.source else label
        fill(self.panel, 0, 0, 480, 272, severity.body)
        draw_overlay_border(
            self.panel,
            0,
            0,
            480,
            272,
            severity.border,
            severity.border_width,
        )
        fill(self.panel, 8, 8, 464, 36, severity.panel)
        fill(self.panel, 8, 44, 464, 2, severity.accent)
        text(self.panel, 16, 13, 448, 26, title, severity.accent, severity.panel)
        lines = self._pages[self._page]
        y = 54
        for line in lines:
            text(self.panel, 16, y, 448, 20, line, self.style.text, severity.body)
            y += 19
        if len(self._pages) > 1:
            text(
                self.panel,
                16,
                200,
                448,
                18,
                f"{self._page + 1}/{len(self._pages)}",
                severity.accent,
                severity.body,
            )

        self._buttons.clear()
        if len(self._pages) > 1:
            self._button(8, 232, 110, 32, "PREV", "back")
            self._button(126, 232, 110, 32, "NEXT", "next")
            self._button(340, 232, 132, 32, "OK", "dismiss")
        else:
            self._button(180, 232, 120, 32, "OK", "dismiss")
        self.modal = True

    def _button(self, x: int, y: int, width: int, height: int, label: str, action: str) -> None:
        draw_overlay_button(self.panel, self.style, x, y, width, height, label)
        self._buttons.append((x, y, width, height, action))
