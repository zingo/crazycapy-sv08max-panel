"""Shared left navigation sidebar for dark theme canvas pages."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ....compat.sv08max.pages import Page
from ....panel.protocol import TouchEvent
from ....panel.serial import Panel
from ....screens.base import ScreenContext
from ....ui.draw import fill, text_font
from .style import (
    ACCENT,
    BG,
    BORDER,
    BUTTON_ACTIVE,
    ICON_MUTED,
    MUTED,
    PANEL,
    TEXT,
    outline,
)

NAV_X = 4
NAV_W = 52
NAV_YS = (8, 72, 136, 200)
NAV_H = 58
NAV_BUTTONS = (
    ("Home", "home", "home"),
    ("Move", "move", "move"),
    ("Files", "files", "files"),
    ("Setup", "settings", "gear"),
)
NAV_PAGES = {
    "home": Page.MAIN,
    "move": Page.MOVE,
    "files": Page.FILES,
    "settings": Page.SYSTEM,
}


def nav_hotspots() -> List[Tuple[int, int, int, int, str]]:
    return [
        (NAV_X, NAV_YS[index], NAV_W, NAV_H, action)
        for index, (_label, action, _icon) in enumerate(NAV_BUTTONS)
    ]


_ICON_BITMAPS = {
    "home": (
        "........................",
        "...........##...........",
        "..........####..........",
        ".........######.####....",
        "........############....",
        ".......#############....",
        "......##############....",
        ".....###############....",
        "....################....",
        "...##################...",
        "..####################..",
        "..####################..",
        "..####################..",
        "..####################..",
        "..####################..",
        "..####################..",
        "..########....########..",
        "..########....########..",
        "..########....########..",
        "..########....########..",
        "..########....########..",
        "..########....########..",
        "...######......######...",
        "........................",
    ),
    "move": (
        "...........##...........",
        "..........####..........",
        ".........######.........",
        "........########........",
        "........##.##.##........",
        "...........##...........",
        "...........##...........",
        "...........##...........",
        "...##......##......##...",
        "..###..............###..",
        ".##..................##.",
        "#########......#########",
        "#########......#########",
        ".##..................##.",
        "..###..............###..",
        "...##......##......##...",
        "...........##...........",
        "...........##...........",
        "...........##...........",
        "........##.##.##........",
        "........########........",
        ".........######.........",
        "..........####..........",
        "...........##...........",
    ),
    "files": (
        "........................",
        "...#######..............",
        ".###########............",
        ".##.......###...........",
        ".#####################..",
        ".######################.",
        "########################",
        "########################",
        "########################",
        "########################",
        "########################",
        "########################",
        "########################",
        ".######################.",
        ".######################.",
        ".######################.",
        ".######################.",
        ".######################.",
        ".######################.",
        ".######################.",
        "..####################..",
        "........................",
        "........................",
        "........................",
    ),
    "gear": (
        "..........####..........",
        "..........####..........",
        ".........######.........",
        "...##################...",
        "...##################...",
        "...##################...",
        "...##################...",
        "...##################...",
        "...#######....#######...",
        "..#######......#######..",
        "########........########",
        "########........########",
        "########........########",
        "########........########",
        "..#######......#######..",
        "...#######....#######...",
        "...##################...",
        "...##################...",
        "...##################...",
        "...##################...",
        "...##################...",
        ".........######.........",
        "..........####..........",
        "..........####..........",
    ),
}


def _draw_icon(panel: Panel, icon: str, cx: int, y: int, color: int) -> None:
    rows = _ICON_BITMAPS.get(icon)
    if rows is None:
        return
    left = cx - 12
    top = y + 1
    for offset, row in enumerate(rows):
        start: Optional[int] = None
        for dx in range(len(row) + 1):
            filled = dx < len(row) and row[dx] == "#"
            if filled and start is None:
                start = dx
            elif not filled and start is not None:
                fill(panel, left + start, top + offset, dx - start, 1, color)
                start = None


def draw_nav_button(
    panel: Panel,
    index: int,
    active_action: str,
    pressed: bool = False,
) -> None:
    label, action, icon = NAV_BUTTONS[index]
    x = NAV_X
    y = NAV_YS[index]
    active = action == active_action
    if pressed:
        bg = ACCENT
        border = TEXT
        icon_color = BG
        label_color = BG
    else:
        bg = BUTTON_ACTIVE if active else PANEL
        border = ACCENT if active else BORDER
        icon_color = ACCENT if active else ICON_MUTED
        label_color = TEXT if active else MUTED
    fill(panel, x, y, NAV_W, NAV_H, bg)
    outline(panel, x, y, NAV_W, NAV_H, border)
    if active and not pressed:
        fill(panel, x + 1, y + 1, 3, NAV_H - 2, ACCENT)
    _draw_icon(panel, icon, x + NAV_W // 2, y + 7, icon_color)
    text_font(
        panel,
        x + 1,
        y + 36,
        NAV_W - 2,
        14,
        label,
        label_color,
        bg,
        1,
        1,
        transparent=True,
    )


def nav_index(action: str) -> int | None:
    for index, (_label, candidate, _icon) in enumerate(NAV_BUTTONS):
        if candidate == action:
            return index
    return None


def hit_nav(x: int, y: int) -> Optional[str]:
    for left, top, width, height, action in nav_hotspots():
        if left <= x < left + width and top <= y < top + height:
            return action
    return None


def activate_nav(action: str, ctx: ScreenContext) -> bool:
    page = NAV_PAGES.get(action)
    if page is None:
        return False
    ctx.show_page(page)
    return True


def redraw_nav_button(
    panel: Panel,
    action: str,
    active_action: str,
    pressed: bool = False,
) -> bool:
    index = nav_index(action)
    if index is None:
        return False
    draw_nav_button(panel, index, active_action, pressed)
    return True


def draw_sidebar(
    panel: Panel,
    active_action: str,
    pressed_action: str | None = None,
) -> None:
    for index, (_label, action, _icon) in enumerate(NAV_BUTTONS):
        draw_nav_button(panel, index, active_action, action == pressed_action)


class SidebarController:
    def __init__(self, panel: Panel, active_action: str) -> None:
        self.panel = panel
        self.active_action = active_action
        self.pressed: Optional[str] = None

    def reset(self) -> None:
        self.pressed = None

    def draw(self) -> None:
        draw_sidebar(self.panel, self.active_action)

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.pressed:
            if self.pressed is None:
                return False
            redraw_nav_button(
                self.panel, self.pressed, self.active_action, False
            )
            self.pressed = None
            return True
        action = hit_nav(event.x, event.y)
        if action is None:
            return False
        if self.pressed is not None:
            redraw_nav_button(
                self.panel, self.pressed, self.active_action, False
            )
        self.pressed = action
        redraw_nav_button(self.panel, action, self.active_action, True)
        activate_nav(action, ctx)
        return True
