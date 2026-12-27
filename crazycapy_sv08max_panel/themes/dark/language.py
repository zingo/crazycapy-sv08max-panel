"""Dark canvas language selection page."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ...compat.sv08max.pages import LanguageWidget, Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...screens.language import LanguageScreen as StockLanguageScreen
from ...ui.draw import fill, text_font
from .common.nav import SidebarController, activate_nav
from .common.style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    BUTTON_BG,
    MUTED,
    PANEL,
    SCREEN_H,
    SCREEN_W,
    TEXT,
    WARNING,
    contains,
    draw_button,
    outline,
)

_BACK_RECT = (64, 8, 66, 26)
_TITLE_RECT = (138, 12, 320, 18)
_TILE_XS = (64, 272)
_TILE_YS = (48, 90, 132, 174)
_TILE_W = 200
_TILE_H = 36
_NOTE_RECT = (64, 216, 408, 14)
_HINT_RECT = (64, 242, 408, 14)
_LANGUAGES = (
    ("en", "English"),
    ("zh", "Chinese"),
    ("ja", "Japanese"),
    ("de", "German"),
    ("es", "Spanish"),
    ("fr", "French"),
    ("pt", "Portuguese"),
    ("it", "Italian"),
)


class LanguageScreen(StockLanguageScreen):
    page = Page.LANGUAGE

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = 1,
    ) -> None:
        super().__init__(panel, state)
        self.panel = panel
        self.state = state
        self.display_page = display_page
        self._sidebar = SidebarController(panel, "settings")
        self._drawn_key: Optional[object] = None
        self._pressed: Optional[str] = None

    def reset(self) -> None:
        self._sidebar.reset()
        self._drawn_key = None
        self._pressed = None

    def _tiles(self) -> List[Tuple[Tuple[int, int, int, int], str, str]]:
        tiles = []
        for index, (code, label) in enumerate(_LANGUAGES):
            x = _TILE_XS[index % 2]
            y = _TILE_YS[index // 2]
            tiles.append(((x, y, _TILE_W, _TILE_H), code, label))
        return tiles

    def _draw_tile(
        self,
        rect: Tuple[int, int, int, int],
        label: str,
        selected: bool,
        pressed: bool,
    ) -> None:
        x, y, w, h = rect
        bg = BUTTON_BG if pressed else (BUTTON_ACTIVE if selected else PANEL)
        border = ACCENT if (pressed or selected) else BORDER
        fill(self.panel, x, y, w, h, bg)
        outline(self.panel, x, y, w, h, border)
        text_font(
            self.panel, x + 10, y + 10, w - 20, 16, label,
            ACCENT if selected else TEXT, bg, 2, 0,
        )

    def _draw(self) -> None:
        current = self.state.language or "en"
        self.panel.send(visibility("t0", 0))
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        self._sidebar.draw()
        draw_button(self.panel, _BACK_RECT, "BACK", BUTTON_BG, BORDER, TEXT)
        text_font(self.panel, *_TITLE_RECT, "LANGUAGE", ACCENT, BG, 2, 0)
        fill(self.panel, 64, 36, 408, 1, BORDER)
        for rect, code, label in self._tiles():
            self._draw_tile(rect, label, code == current, False)
        text_font(
            self.panel, *_NOTE_RECT,
            "NOTE: LANGUAGE APPLIES TO STOCK THEME ONLY",
            WARNING, BG, 1, 0,
        )
        text_font(
            self.panel, *_HINT_RECT,
            f"CURRENT: {current.upper()}", MUTED, BG, 1, 0,
        )

    def update(self) -> None:
        key = (self.state.language,)
        if key == self._drawn_key:
            return
        self._drawn_key = key
        self._pressed = None
        self._draw()

    def _redraw_action(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_button(
                self.panel, _BACK_RECT, "BACK", BUTTON_BG, BORDER, TEXT,
                pressed=pressed,
            )
            return
        for rect, code, label in self._tiles():
            if code == action:
                self._draw_tile(
                    rect,
                    label,
                    code == (self.state.language or "en"),
                    pressed,
                )
                return

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            ctx.show_page(Page.SYSTEM)
        else:
            ctx.set_language(action)
            self._drawn_key = None
            self.update()

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        if widget == LanguageWidget.BACK:
            self._activate("back", ctx)
            return True
        nav: dict[int, str] = {
            LanguageWidget.MENU_MAIN: "home",
            LanguageWidget.MENU_TOOLS: "move",
            LanguageWidget.MENU_FILES: "files",
            LanguageWidget.MENU_SETTINGS: "settings",
            LanguageWidget.MENU_SYSTEM: "settings",
            LanguageWidget.MENU_NETWORK: "network",
        }
        action = nav.get(widget)
        if action == "network":
            ctx.show_page(Page.WIFI_LIST)
            return True
        if action is None:
            return widget == LanguageWidget.MENU_LEVEL
        activate_nav(action, ctx)
        return True

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if self._sidebar.handle_touch(event, ctx):
            return True
        if not event.pressed:
            if self._pressed is not None:
                pressed_action = self._pressed
                self._pressed = None
                self._redraw_action(pressed_action, False)
            return False
        action: Optional[str] = None
        if contains(_BACK_RECT, event.x, event.y):
            action = "back"
        else:
            action = next(
                (
                    code
                    for rect, code, _label in self._tiles()
                    if contains(rect, event.x, event.y)
                ),
                None,
            )
        if action is None:
            return False
        if self._pressed is not None:
            self._redraw_action(self._pressed, False)
        self._pressed = action
        self._redraw_action(action, True)
        self._activate(action, ctx)
        return True

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False
