"""Dark canvas Adjust page (stock page 22 replacement)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ...compat.sv08max.pages import Page
from ...moonraker.state import PrinterState
from ...panel.protocol import TouchEvent, visibility
from ...panel.serial import Panel
from ...screens.base import ScreenContext
from ...ui.draw import fill, text_font
from .common.style import (
    ACCENT,
    BED_COLOR,
    BG,
    BORDER,
    BUTTON_BG,
    MUTED,
    PANEL,
    SCREEN_H,
    SCREEN_W,
    STOP_BG,
    STOP_BORDER,
    TEXT,
    WARNING,
    CachedText,
    draw_button,
    draw_button_frame,
    outline,
)

_BACK_RECT = (10, 6, 86, 28)
_PAUSE_RECT = (318, 6, 73, 28)
_STOP_RECT = (395, 6, 73, 28)
_SPEED_CARD = (10, 42, 360, 70)
_FLOW_CARD = (10, 117, 360, 70)
_FAN_CARD = (10, 192, 360, 70)
_Z_CARD = (382, 38, 88, 224)
_SPEED_RESET_RECT = (288, 44, 72, 20)
_FLOW_RESET_RECT = (288, 119, 72, 20)
_FAN_RESET_RECT = (288, 194, 72, 20)

_PERCENT_BUTTON_W = 34
_PERCENT_BUTTON_H = 40
_PERCENT_ROW_OFFSET = 24


def _percent_buttons(y: int) -> tuple[tuple[int, int, int, int, int, int], ...]:
    buttons = []
    for x, step in zip((20, 56, 92, 128), (25, 10, 5, 1)):
        buttons.append((x, y, _PERCENT_BUTTON_W, _PERCENT_BUTTON_H, step, -1))
    for x, step in zip((218, 254, 290, 326), (1, 5, 10, 25)):
        buttons.append((x, y, _PERCENT_BUTTON_W, _PERCENT_BUTTON_H, step, 1))
    return tuple(buttons)


_SPEED_DIRECT = _percent_buttons(_SPEED_CARD[1] + _PERCENT_ROW_OFFSET)
_FLOW_DIRECT = _percent_buttons(_FLOW_CARD[1] + _PERCENT_ROW_OFFSET)
_FAN_DIRECT = _percent_buttons(_FAN_CARD[1] + _PERCENT_ROW_OFFSET)
_PERCENT_CARDS = (
    ("speed", _SPEED_CARD, _SPEED_DIRECT, _SPEED_RESET_RECT, "SPEED 10-500%"),
    ("flow", _FLOW_CARD, _FLOW_DIRECT, _FLOW_RESET_RECT, "FLOW 80-120%"),
    ("fan", _FAN_CARD, _FAN_DIRECT, _FAN_RESET_RECT, "FAN 0-100%"),
)
_Z_DIRECT = (
    ((390, 61, 72, 23), 0.5, 1),
    ((390, 90, 72, 23), 0.1, 1),
    ((390, 119, 72, 23), 0.01, 1),
    ((390, 174, 72, 23), 0.01, -1),
    ((390, 203, 72, 23), 0.1, -1),
    ((390, 232, 72, 23), 0.5, -1),
)

_Z_STEPS = (0.01, 0.1, 0.5)
_PCT_STEPS = (1, 5, 10, 25)


class OperateScreen:
    page = Page.OPERATE

    def __init__(
        self,
        panel: Panel,
        state: PrinterState,
        display_page: int = 1,
    ) -> None:
        self.panel = panel
        self.state = state
        self.display_page = display_page
        self._drawn = False
        self._text = CachedText()
        self._pressed: Optional[str] = None
        self.z_step = 0.1
        self.percent_step = 1
        self._z_index = 1
        self._pct_index = 0

    def reset(self) -> None:
        self._drawn = False
        self._text.reset()
        self._pressed = None

    def update(self) -> None:
        if not self._drawn:
            self.panel.send(visibility("t0", 0))
            self._draw_chrome()
            self._text.reset()
            self._drawn = True
        self._sync_values()

    def _sync_values(self) -> None:
        state = self.state
        if state.print_state == "paused":
            status, status_color = "PAUSED", WARNING
        elif state.print_state == "printing":
            status, status_color = "PRINTING", ACCENT
        else:
            status, status_color = state.print_state.upper() or "IDLE", MUTED
        self._text.set(
            self.panel,
            "status",
            104,
            22,
            80,
            9,
            status,
            status_color,
            BG,
            1,
            0,
        )
        speed = state.print_speed / 60.0 * state.print_speed_factor
        self._text.set(
            self.panel,
            "actual_speed",
            186,
            16,
            62,
            14,
            f"{int(round(speed))}mm/s",
            TEXT,
            BG,
            2,
            0,
        )
        self._text.set(
            self.panel,
            "pause_label",
            320,
            14,
            69,
            12,
            "RESUME" if state.print_state == "paused" else "PAUSE",
            TEXT,
            BUTTON_BG,
            1,
            1,
        )
        self._text.set(
            self.panel,
            "speed",
            168,
            75,
            44,
            22,
            f"{int(round(state.print_speed_factor * 100))}%",
            ACCENT,
            PANEL,
            2,
            1,
        )
        self._text.set(
            self.panel,
            "flow",
            168,
            150,
            44,
            22,
            f"{int(round(state.flow_factor * 100))}%",
            ACCENT,
            PANEL,
            2,
            1,
        )
        fan = max(0.0, min(1.0, state.fans.get("fan", 0.0)))
        self._text.set(
            self.panel,
            "fan",
            168,
            225,
            44,
            22,
            f"{int(round(fan * 100))}%",
            ACCENT,
            PANEL,
            2,
            1,
        )
        self._text.set(
            self.panel,
            "z_offset",
            390,
            145,
            72,
            22,
            f"{state.z_offset:+.2f}",
            BED_COLOR,
            PANEL,
            2,
            1,
        )

    def _redraw_button(self, action: str, pressed: bool) -> None:
        if action == "back":
            draw_button(self.panel, _BACK_RECT, "BACK", pressed=pressed)
            return
        if action == "pause":
            label = "RESUME" if self.state.print_state == "paused" else "PAUSE"
            draw_button(self.panel, _PAUSE_RECT, label, pressed=pressed)
            return
        if action == "stop":
            draw_button(
                self.panel,
                _STOP_RECT,
                "STOP",
                STOP_BG,
                STOP_BORDER,
                TEXT,
                pressed=pressed,
            )
            return
        for kind, _card, direct, reset, _title in _PERCENT_CARDS:
            if action == f"{kind}_reset":
                draw_button(
                    self.panel,
                    reset,
                    "RESET 100%",
                    BUTTON_BG,
                    BORDER,
                    TEXT,
                    pressed=pressed,
                )
                return
            for x, y, w, h, step, direction in direct:
                if action != f"{kind}:{direction}:{step}":
                    continue
                label = f"{'+' if direction > 0 else '-'}{step}%"
                if direction > 0:
                    draw_button(
                        self.panel,
                        (x, y, w, h),
                        label,
                        BUTTON_BG,
                        ACCENT,
                        ACCENT,
                        pressed=pressed,
                    )
                else:
                    draw_button(
                        self.panel,
                        (x, y, w, h),
                        label,
                        pressed=pressed,
                    )
                return
        for rect, z_step, direction in _Z_DIRECT:
            if action != f"z:{direction}:{z_step}":
                continue
            sign = "+" if direction > 0 else "-"
            label = f"{sign}{z_step:g}"
            if direction > 0:
                draw_button(
                    self.panel,
                    rect,
                    label,
                    BUTTON_BG,
                    BED_COLOR,
                    BED_COLOR,
                    pressed=pressed,
                )
            else:
                draw_button(self.panel, rect, label, pressed=pressed)
            return

    def _draw_panel(self, rect: Tuple[int, int, int, int], title: str) -> None:
        x, y, w, h = rect
        fill(self.panel, x, y, w, h, PANEL)
        outline(self.panel, x, y, w, h, BORDER)
        lines = title.split("\n")
        if len(lines) == 1:
            text_font(
                self.panel,
                x + 6,
                y + 6,
                w - 12,
                10,
                title,
                MUTED,
                PANEL,
                1,
                1,
            )
            return
        for index, line in enumerate(lines):
            text_font(
                self.panel,
                x + 4,
                y + 2 + index * 11,
                w - 8,
                10,
                line,
                MUTED,
                PANEL,
                1,
                1,
            )

    def _draw_chrome(self) -> None:
        fill(self.panel, 0, 0, SCREEN_W, SCREEN_H, BG)
        draw_button(self.panel, _BACK_RECT, "BACK")
        text_font(self.panel, 104, 7, 80, 14, "ADJUST", ACCENT, BG, 2, 0)
        text_font(self.panel, 186, 6, 62, 9, "SPEED", MUTED, BG, 1, 0)
        draw_button_frame(self.panel, _PAUSE_RECT)
        draw_button(self.panel, _STOP_RECT, "STOP", STOP_BG, STOP_BORDER, TEXT)
        for kind, card, direct, reset, title in _PERCENT_CARDS:
            self._draw_panel(card, title)
            draw_button(self.panel, reset, "RESET 100%", BUTTON_BG, BORDER, TEXT)
            for x, y, w, h, step, direction in direct:
                label = f"{'+' if direction > 0 else '-'}{step}%"
                if direction > 0:
                    draw_button(self.panel, (x, y, w, h), label, BUTTON_BG, ACCENT, ACCENT)
                else:
                    draw_button(self.panel, (x, y, w, h), label)
        self._draw_panel(_Z_CARD, "Z OFFSET\n(mm)")
        for rect, z_step, direction in _Z_DIRECT:
            sign = "+" if direction > 0 else "-"
            label = f"{sign}{z_step:g}"
            if direction > 0:
                draw_button(self.panel, rect, label, BUTTON_BG, BED_COLOR, BED_COLOR)
            else:
                draw_button(self.panel, rect, label)

    def _select_z(self, index: int) -> None:
        self._z_index = index
        self.z_step = _Z_STEPS[index]

    def _select_pct(self, index: int) -> None:
        self._pct_index = index
        self.percent_step = _PCT_STEPS[index]

    def _adjust_z(self, step: float, direction: int, ctx: ScreenContext) -> None:
        sign = "+" if direction > 0 else "-"
        ctx.run_gcode(f"SET_GCODE_OFFSET Z_ADJUST={sign}{step:g} MOVE=1")

    def _adjust_percent(
        self,
        kind: str,
        step: int,
        direction: int,
        ctx: ScreenContext,
    ) -> None:
        if kind == "flow":
            value = int(round(self.state.flow_factor * 100))
            value += direction * step
            value = max(80, min(120, value))
            ctx.run_gcode(f"M221 S{value}")
        else:
            value = int(round(self.state.print_speed_factor * 100))
            value += direction * step
            value = max(10, min(500, value))
            ctx.run_gcode(f"M220 S{value}")

    def _adjust_fan(self, step: int, direction: int, ctx: ScreenContext) -> None:
        fan = max(0.0, min(1.0, self.state.fans.get("fan", 0.0)))
        value = int(round(fan * 100)) + direction * step
        value = max(0, min(100, value))
        ctx.run_gcode(f"M106 S{int(round(value * 255.0 / 100.0))}")

    def _activate(self, action: str, ctx: ScreenContext) -> None:
        if action == "back":
            ctx.return_page()
        elif action == "pause":
            ctx.run_gcode("PAUSE" if self.state.print_state == "printing" else "RESUME")
        elif action == "stop":
            ctx.show_page(Page.IF_STOP)
        elif action.startswith("zstep:"):
            self._select_z(int(action.split(":", 1)[1]))
        elif action.startswith("pct:"):
            self._select_pct(int(action.split(":", 1)[1]))
        elif action.startswith("z:"):
            _, direction, step = action.split(":")
            self._adjust_z(float(step), int(direction), ctx)
        elif action.startswith("flow:"):
            _, direction, step = action.split(":")
            self._adjust_percent("flow", int(step), int(direction), ctx)
        elif action.startswith("speed:"):
            _, direction, step = action.split(":")
            self._adjust_percent("speed", int(step), int(direction), ctx)
        elif action.startswith("fan:"):
            _, direction, step = action.split(":")
            self._adjust_fan(int(step), int(direction), ctx)
        elif action == "flow_reset":
            ctx.run_gcode("M221 S100")
        elif action == "speed_reset":
            ctx.run_gcode("M220 S100")
        elif action == "fan_reset":
            ctx.run_gcode("M106 S255")

    def handle_touch(self, event: TouchEvent, ctx: ScreenContext) -> bool:
        if not event.valid():
            return False
        if not event.pressed:
            if self._pressed is not None:
                self._redraw_button(self._pressed, False)
                self._pressed = None
            return False
        items: List[Tuple[Tuple[int, int, int, int], str]] = [
            (_BACK_RECT, "back"),
            (_PAUSE_RECT, "pause"),
            (_STOP_RECT, "stop"),
        ]
        for kind, _card, direct, reset, _title in _PERCENT_CARDS:
            items.append((reset, f"{kind}_reset"))
            for x, y, w, h, step, direction in direct:
                items.append(((x, y, w, h), f"{kind}:{direction}:{step}"))
        for rect, z_step, direction in _Z_DIRECT:
            items.append((rect, f"z:{direction}:{z_step}"))
        for (x, y, w, h), action in items:
            if x <= event.x < x + w and y <= event.y < y + h:
                if self._pressed is not None:
                    self._redraw_button(self._pressed, False)
                self._pressed = action
                self._redraw_button(action, True)
                self._activate(action, ctx)
                return True
        return False

    def handle_component(self, widget: int, ctx: ScreenContext) -> bool:
        actions = {
            0: "back",
            1: "zstep:0",
            2: "zstep:1",
            3: "zstep:2",
            6: "pct:0",
            7: "pct:1",
            8: "pct:2",
            9: "pct:3",
        }
        if widget == 4:
            self._adjust_z(self.z_step, 1, ctx)
            return True
        if widget == 5:
            self._adjust_z(self.z_step, -1, ctx)
            return True
        if widget in (10, 11):
            self._adjust_percent("flow", self.percent_step, 1 if widget == 11 else -1, ctx)
            return True
        if widget in (12, 13):
            self._adjust_percent("speed", self.percent_step, 1 if widget == 13 else -1, ctx)
            return True
        action = actions.get(widget)
        if action is None:
            return False
        self._activate(action, ctx)
        return True

    def handle_slider(self, widget: int, value: int, ctx: ScreenContext) -> bool:
        return False
