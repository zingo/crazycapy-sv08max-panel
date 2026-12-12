"""Self-drawn prompt overlay for Moonraker/Demon action prompts."""

from __future__ import annotations

from typing import List, Tuple

from ..panel.protocol import page as page_command
from ..panel.protocol import raw, text_lines, visibility
from ..panel.serial import Panel
from ..prompt import Prompt
from ..theme import rgb565
from .draw import fill, text, wrap_lines

_BG = rgb565(20, 24, 32)
_PANEL = rgb565(38, 44, 56)
_BUTTON = rgb565(47, 57, 72)
_TEXT = rgb565(236, 239, 244)
_ACCENT = rgb565(0, 247, 255)


class PromptOverlay:
    def __init__(self, panel: Panel) -> None:
        self.panel = panel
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
        if not prompt.buttons and len(t0_text) <= 200 and len(t0_lines) <= 5:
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
        self.panel.send(page_command(1))
        self.panel.send(visibility("t0", 0))
        self.panel.send(raw("sendxy=1"))
        self._t0_mode = False
        fill(self.panel, 0, 0, 480, 272, _BG)
        fill(self.panel, 8, 8, 464, 34, _PANEL)
        text(self.panel, 16, 12, 400, 26, prompt.title, _ACCENT, _PANEL)
        fill(self.panel, 432, 8, 40, 34, _PANEL)
        text(self.panel, 444, 12, 20, 26, "X", _ACCENT, _PANEL)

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
            text(self.panel, 16, 50 + index * 19, 448, 20, line, _TEXT, _BG)
        self._text_rect = (8, 48, 464, start_y - 52)
        if len(self._pages) > 1:
            indicator = f"{self._page + 1}/{len(self._pages)} TAP FOR MORE"
            text(self.panel, 16, start_y - 20, 448, 18, indicator, _ACCENT, _BG)

        self._buttons.clear()
        width = 216 if columns == 2 else 448
        for index, button in enumerate(buttons):
            col = index % columns
            row = index // columns
            x = 8 + col * 232
            by = start_y + row * (button_height + gap)
            fill(self.panel, x, by, width, button_height, _BUTTON)
            text(self.panel, x + 4, by + 6, width - 8, 20, button.label, _TEXT, _BUTTON)
            self._buttons.append((x, by, width, button_height, button.command))
        self._buttons.append((432, 8, 40, 34, "__dismiss__"))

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
