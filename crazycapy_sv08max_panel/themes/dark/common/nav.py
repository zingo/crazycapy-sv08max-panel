"""Theme-aware navigation dispatcher for dark canvas pages."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ....panel.protocol import TouchEvent
from ....panel.serial import Panel
from ....screens.base import ScreenContext
from . import nav_base

NAV_BUTTONS = nav_base.NAV_BUTTONS
NAV_H = nav_base.NAV_H
NAV_PAGES = nav_base.NAV_PAGES
NAV_W = nav_base.NAV_W
NAV_X = nav_base.NAV_X
NAV_YS = nav_base.NAV_YS
_ICON_BITMAPS = nav_base._ICON_BITMAPS


def _nav_override():
    from ... import load_active_nav

    return load_active_nav()


def _call(name: str, *args, **kwargs):
    module = _nav_override()
    if module is not None:
        candidate = getattr(module, name, None)
        if candidate is not None:
            return candidate(*args, **kwargs)
    return getattr(nav_base, name)(*args, **kwargs)


def nav_hotspots() -> List[Tuple[int, int, int, int, str]]:
    return _call("nav_hotspots")


def draw_nav_button(
    panel: Panel,
    index: int,
    active_action: str,
    pressed: bool = False,
) -> None:
    _call("draw_nav_button", panel, index, active_action, pressed)


def nav_index(action: str) -> int | None:
    return _call("nav_index", action)


def hit_nav(x: int, y: int) -> Optional[str]:
    return _call("hit_nav", x, y)


def activate_nav(action: str, ctx: ScreenContext) -> bool:
    return bool(_call("activate_nav", action, ctx))


def redraw_nav_button(
    panel: Panel,
    action: str,
    active_action: str,
    pressed: bool = False,
) -> bool:
    return bool(_call("redraw_nav_button", panel, action, active_action, pressed))


def draw_sidebar(
    panel: Panel,
    active_action: str,
    pressed_action: str | None = None,
) -> None:
    _call("draw_sidebar", panel, active_action, pressed_action)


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
            redraw_nav_button(self.panel, self.pressed, self.active_action, False)
            self.pressed = None
            return True
        action = hit_nav(event.x, event.y)
        if action is None:
            return False
        if self.pressed is not None:
            redraw_nav_button(self.panel, self.pressed, self.active_action, False)
        self.pressed = action
        redraw_nav_button(self.panel, action, self.active_action, True)
        activate_nav(action, ctx)
        return True
