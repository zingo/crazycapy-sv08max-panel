"""Industrial bottom navigation tabs."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ....panel.serial import Panel
from ....screens.base import ScreenContext
from ....ui.draw import fill, text_font
from ... import load_theme_palette, theme_for_package
from ...dark.common.nav_base import NAV_BUTTONS, NAV_PAGES

P = load_theme_palette(theme_for_package(__package__))
NAV_XS = (8, 126, 244, 362)
NAV_Y = 214
NAV_W = 108
NAV_H = 48


def nav_hotspots() -> List[Tuple[int, int, int, int, str]]:
    return [
        (NAV_XS[index], NAV_Y, NAV_W, NAV_H, action)
        for index, (_label, action, _icon) in enumerate(NAV_BUTTONS)
    ]


def _outline(panel: Panel, x: int, y: int, w: int, h: int, color: int) -> None:
    fill(panel, x, y, w, 1, color)
    fill(panel, x, y + h - 1, w, 1, color)
    fill(panel, x, y, 1, h, color)
    fill(panel, x + w - 1, y, 1, h, color)


def draw_nav_button(
    panel: Panel,
    index: int,
    active_action: str,
    pressed: bool = False,
) -> None:
    label, action, _icon = NAV_BUTTONS[index]
    x = NAV_XS[index]
    y = NAV_Y
    width = NAV_W
    height = NAV_H
    active = action == active_action
    if pressed:
        bg = P["text"]
        border = P["accent"]
        fg = P["bg"]
        number_color = P["bg"]
    elif active:
        bg = P["accent"]
        border = P["accent"]
        fg = P["bg"]
        number_color = P["bg"]
    else:
        bg = P["panel"]
        border = P["grid"]
        fg = P["text"]
        number_color = P["muted"]
    fill(panel, x, y, width, height, bg)
    _outline(panel, x, y, width, height, border)
    text_font(
        panel,
        x + 8,
        y + 4,
        width - 30,
        10,
        f"{index + 1:02d}",
        number_color,
        bg,
        1,
        0,
    )
    text_font(
        panel,
        x,
        y + 21,
        width,
        14,
        label.upper(),
        fg,
        bg,
        1,
        1,
    )
    fill(
        panel,
        x + width - 14,
        y + 7,
        6,
        6,
        P["accent"] if active or pressed else P["grid"],
    )


def nav_index(action: str) -> Optional[int]:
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
    pressed_action: Optional[str] = None,
) -> None:
    for index, (_label, action, _icon) in enumerate(NAV_BUTTONS):
        draw_nav_button(panel, index, active_action, action == pressed_action)
