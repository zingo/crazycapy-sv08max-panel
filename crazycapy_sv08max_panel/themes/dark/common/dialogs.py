"""Shared dark-theme dialog and status page drawing helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from ....compat.sv08max.pages import Page
from ....panel.protocol import TouchEvent, visibility
from ....panel.serial import Panel
from ....screens.base import BaseScreen, ScreenContext
from ....ui.draw import fill, text_font, wrap_lines
from .style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_BG,
    PANEL,
    SCREEN_H,
    SCREEN_W,
    STOP_BG,
    STOP_BORDER,
    TEXT,
    draw_button,
    outline,
)

BUTTON_ONE = (170, 216, 140, 40)
BUTTON_LEFT = (24, 216, 208, 40)
BUTTON_RIGHT = (248, 216, 208, 40)


@dataclass(frozen=True)
class DialogButton:
    action: str
    rect: Tuple[int, int, int, int]
    label: str
    primary: bool = False
    danger: bool = False


def contains(rect: Tuple[int, int, int, int], x: int, y: int) -> bool:
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def center(rect: Tuple[int, int, int, int]) -> Tuple[int, int]:
    left, top, width, height = rect
    return left + width // 2, top + height // 2


def draw_dialog_chrome(
    panel: Panel,
    title: str,
    *,
    accent: int = ACCENT,
    border: int = BORDER,
) -> None:
    fill(panel, 0, 0, SCREEN_W, SCREEN_H, BG)
    outline(panel, 0, 0, SCREEN_W, SCREEN_H, border)
    fill(panel, 8, 8, 464, 38, PANEL)
    outline(panel, 8, 8, 464, 38, BORDER)
    fill(panel, 8, 46, 464, 2, accent)
    text_font(panel, 18, 15, 444, 24, title, accent, PANEL, 2, 0)


def draw_dialog_message(
    panel: Panel,
    message: str,
    *,
    y: int = 62,
    wrap: int = 54,
    max_lines: int | None = None,
) -> List[str]:
    lines = wrap_lines(message, wrap)
    if max_lines is not None:
        lines = lines[:max_lines]
    for index, line in enumerate(lines):
        text_font(panel, 18, y + index * 20, 444, 18, line, TEXT, BG, 2, 0)
    return lines


def draw_dialog_button(
    panel: Panel,
    rect: Tuple[int, int, int, int],
    label: str,
    *,
    primary: bool = False,
    danger: bool = False,
    pressed: bool = False,
    accent: int = ACCENT,
) -> None:
    if danger:
        draw_button(
            panel, rect, label, STOP_BG, STOP_BORDER, TEXT,
            font=2, height=18, pressed=pressed,
        )
    elif primary:
        draw_button(
            panel, rect, label, BUTTON_BG, accent, accent,
            font=2, height=18, pressed=pressed,
        )
    else:
        draw_button(
            panel, rect, label, BUTTON_BG, BORDER, TEXT,
            font=2, height=18, pressed=pressed,
        )


def draw_status_page(
    panel: Panel,
    title: str,
    message: str,
    *,
    accent: int = ACCENT,
    border: int | None = None,
) -> None:
    draw_dialog_chrome(panel, title, accent=accent, border=border or accent)
    text_font(panel, 30, 124, 420, 24, message, TEXT, BG, 2, 1)


class StatusScreen(BaseScreen):
    page: Page
    title = ""
    message = ""
    accent = ACCENT
    border: Optional[int] = None

    def __init__(self, panel: Panel, display_page: int = 1) -> None:
        self.panel = panel
        self.display_page = display_page
        self._drawn = False

    def reset(self) -> None:
        self._drawn = False

    def update(self) -> None:
        if self._drawn:
            return
        self.panel.send(visibility("t0", 0))
        draw_status_page(
            self.panel,
            self.title,
            self.message,
            accent=self.accent,
            border=self.border,
        )
        self._drawn = True


class DialogScreen:
    page: Page
    title = ""
    accent = ACCENT
    border = BORDER
    message_wrap = 54
    buttons: Tuple[DialogButton, ...] = ()

    def __init__(
        self,
        panel: Panel,
        *args,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, *args)  # type: ignore[call-arg]
        self.panel = panel
        self.display_page = display_page
        self._drawn = False
        self._dialog_state: object = None
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        self._drawn = False
        self._pressed = None

    def _dialog_message(self) -> str:
        return ""

    def _dialog_key(self) -> object:
        return None

    def _draw_body(self) -> None:
        message = self._dialog_message()
        if message:
            draw_dialog_message(
                self.panel,
                message,
                wrap=self.message_wrap,
            )

    def _draw_button(self, action: str, pressed: bool) -> None:
        for button in self.buttons:
            if button.action == action:
                draw_dialog_button(
                    self.panel,
                    button.rect,
                    button.label,
                    primary=button.primary,
                    danger=button.danger,
                    accent=self.accent,
                    pressed=pressed,
                )
                return

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        pass

    def update(self) -> None:
        state = self._dialog_key()
        if self._drawn and state == self._dialog_state:
            return
        self.panel.send(visibility("t0", 0))
        draw_dialog_chrome(
            self.panel,
            self.title,
            accent=self.accent,
            border=self.border,
        )
        self._draw_body()
        for button in self.buttons:
            self._draw_button(button.action, False)
        self._dialog_state = state
        self._drawn = True

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._pressed is not None:
                action = self._pressed
                self._pressed = None
                self._draw_button(action, False)
            return False
        for button in self.buttons:
            if contains(button.rect, event.x, event.y):
                if self._pressed is not None:
                    self._draw_button(self._pressed, False)
                self._pressed = button.action
                self._draw_button(button.action, True)
                self._activate(button.action, ctx)
                return True
        return False
