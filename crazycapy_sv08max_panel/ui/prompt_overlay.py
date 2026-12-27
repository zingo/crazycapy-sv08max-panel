"""Self-drawn prompt overlay for Moonraker/Demon action prompts."""

from __future__ import annotations

from typing import List, Tuple

from ..panel.protocol import page as page_command
from ..panel.protocol import raw, text_lines, visibility
from ..panel.serial import Panel
from ..prompt import Prompt
from .draw import fill, text, text_font, wrap_lines
from .overlay_style import (
    DEFAULT_OVERLAY_STYLE,
    OverlayStyle,
    draw_overlay_button,
)

_BACK_RECT = (8, 10, 70, 28)


class PromptOverlay:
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
        self.revision = -1
        self._buttons: List[Tuple[int, int, int, int, str]] = []
        self._prompt: Prompt | None = None
        self._pages: List[List[str]] = []
        self._page = 0
        self._text_rect = (8, 48, 464, 100)
        self._t0_mode = False

    def draw(self, prompt: Prompt) -> None:
        t0_text = prompt.title + "\r" + "\n".join(prompt.text)
        t0_lines = wrap_lines(t0_text, 34)
        if (
            not prompt.buttons
            and len(t0_text) <= 200
            and len(t0_lines) <= 5
            and not self.style.compact_canvas
        ):
            self.panel.send(page_command(5))
            self.panel.send(visibility("b0", 1))
            self.panel.send(raw("sendxy=1"))
            self.panel.send(text_lines("t0", t0_lines))
            self._buttons.clear()
            self._pages = []
            self._page = 0
            self._t0_mode = True
            self.active = True
            self.revision = prompt.revision
            self._prompt = prompt
            return
        self.panel.send(page_command(self.canvas_page))
        self.panel.send(visibility("t0", 0))
        self.panel.send(raw("sendxy=1"))
        self._t0_mode = False
        fill(self.panel, 0, 0, 480, 272, self.style.bg)
        fill(self.panel, 8, 8, 464, 34, self.style.panel)
        fill(self.panel, *_BACK_RECT, self.style.button)
        text_font(
            self.panel,
            *_BACK_RECT,
            "BACK",
            self.style.text,
            self.style.button,
            1,
            1,
        )
        text(self.panel, 88, 12, 376, 26, prompt.title, self.style.accent, self.style.panel)

        buttons = prompt.buttons[:8]
        columns = 2 if len(buttons) > 4 else 1
        rows = (len(buttons) + columns - 1) // columns if buttons else 0
        button_height = 30
        gap = 4
        start_y = max(122, 258 - rows * (button_height + gap)) if rows else 230
        available_lines = max(1, (start_y - 58) // 19)
        lines = wrap_lines("\n".join(prompt.text), 58)
        page_size = max(1, available_lines - 1) if len(lines) > available_lines else available_lines
        self._pages = [
            lines[index : index + page_size] for index in range(0, len(lines), page_size)
        ] or [[]]
        self._page = min(self._page, len(self._pages) - 1)
        for index, line in enumerate(self._pages[self._page]):
            text(self.panel, 16, 50 + index * 19, 448, 20, line, self.style.text, self.style.bg)
        self._text_rect = (8, 48, 464, start_y - 52)
        if len(self._pages) > 1:
            indicator = f"{self._page + 1}/{len(self._pages)} TAP FOR MORE"
            text(self.panel, 16, start_y - 20, 448, 18, indicator, self.style.accent, self.style.bg)

        self._buttons.clear()
        width = 216 if columns == 2 else 448
        for index, button in enumerate(buttons):
            col = index % columns
            row = index // columns
            x = 8 + col * 232
            by = start_y + row * (button_height + gap)
            draw_overlay_button(
                self.panel,
                self.style,
                x,
                by,
                width,
                button_height,
                button.label,
                pad_x=4,
            )
            self._buttons.append((x, by, width, button_height, button.command))
        self._buttons.append((*_BACK_RECT, "__dismiss__"))

        self.active = True
        self.revision = prompt.revision
        self._prompt = prompt

    def clear(self) -> None:
        self.active = False
        self._buttons.clear()
        self._prompt = None
        self._pages = []
        self._page = 0
        self._t0_mode = False

    def handle_touch(self, x: int, y: int) -> str | None:
        if self._t0_mode:
            return "__dismiss__"
        for left, top, width, height, command in self._buttons:
            if left <= x < left + width and top <= y < top + height:
                return command
        left, top, width, height = self._text_rect
        if (
            self._prompt is not None
            and len(self._pages) > 1
            and left <= x < left + width
            and top <= y < top + height
        ):
            self._page = (self._page + 1) % len(self._pages)
            self.draw(self._prompt)
            return None
        if self._prompt is not None and not self._prompt.buttons and len(self._pages) <= 1:
            return "__dismiss__"
        return None
