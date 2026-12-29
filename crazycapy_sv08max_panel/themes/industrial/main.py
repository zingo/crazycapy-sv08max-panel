"""Industrial main dashboard."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from ...compat.sv08max.pages import Page
from ...ui.draw import fill, line, text_font
from .. import load_theme_palette, theme_for_package
from ..shared.custom_common import (
    CustomMainBase,
    heater_readouts,
)

P = load_theme_palette(theme_for_package(__package__))
_CARD_XS = (8, 164, 320)
_CARD_Y = 58
_CARD_W = 148
_CARD_H = 72

_GRAPH_RECT = (9, 145, 302, 60)
_GRAPH_SPEC = (_GRAPH_RECT, (P["accent"], P["text"], P["chamber"]), P["plot_bg"], P["grid"])
_CONTROL_RECT = (320, 140, 152, 66)
_NAV_RECTS = (
    ((8, 214, 108, 48), "home"),
    ((126, 214, 108, 48), "move"),
    ((244, 214, 108, 48), "files"),
    ((362, 214, 108, 48), "settings"),
)
_NAV_LABELS = (
    ("01", "HOME"),
    ("02", "MOVE"),
    ("03", "FILES"),
    ("04", "SETUP"),
)


class MainScreen(CustomMainBase):
    page = Page.MAIN

    def reset(self) -> None:
        super().reset()
        self._bars_state: Dict[str, int] = {}
        self._fan_state: object = None
        self._light_state: object = None
        self._status_state: object = None

    def _draw_chrome(self) -> None:
        fill(self.panel, 0, 0, 480, 272, P["bg"])
        fill(self.panel, 0, 0, 480, 48, P["text"])
        text_font(self.panel, 12, 7, 260, 24, "SV08 MAX", P["bg"], P["text"], 2, 0)
        text_font(
            self.panel,
            12,
            31,
            300,
            10,
            "PRECISION TEMPERATURE CONTROL",
            P["muted"],
            P["text"],
            1,
            0,
        )
        fill(self.panel, 438, 10, 26, 26, P["accent"])
        fill(self.panel, 446, 18, 10, 10, P["text"])
        fill(self.panel, 0, 46, 480, 2, P["accent"])
        for index, _card in enumerate(_CARD_XS):
            x = _CARD_XS[index]
            fill(self.panel, x, _CARD_Y, _CARD_W, _CARD_H, P["panel"])
            fill(self.panel, x, _CARD_Y, _CARD_W, 1, P["grid"])
            fill(self.panel, x, _CARD_Y + _CARD_H - 1, _CARD_W, 1, P["grid"])
            fill(self.panel, x, _CARD_Y, 1, _CARD_H, P["grid"])
            fill(self.panel, x + _CARD_W - 1, _CARD_Y, 1, _CARD_H, P["grid"])
            text_font(self.panel, x + 124, _CARD_Y + 7, 16, 10, "C", P["muted"], P["panel"], 1, 2)
        fill(self.panel, 8, 140, 304, 66, P["plot_bg"])
        text_font(self.panel, 14, 143, 120, 10, "THERMAL 30m", P["muted"], P["plot_bg"], 1, 0)
        fill(self.panel, 8, 140, 304, 1, P["grid"])
        fill(self.panel, 8, 205, 304, 1, P["grid"])
        fill(self.panel, 8, 140, 1, 66, P["grid"])
        fill(self.panel, 311, 140, 1, 66, P["grid"])
        cx, cy, cw, ch = _CONTROL_RECT
        fill(self.panel, cx, cy, cw, ch, P["panel"])
        fill(self.panel, cx, cy, cw, 1, P["grid"])
        fill(self.panel, cx, cy + ch - 1, cw, 1, P["grid"])
        fill(self.panel, cx, cy, 1, ch, P["grid"])
        fill(self.panel, cx + cw - 1, cy, 1, ch, P["grid"])
        text_font(self.panel, cx + 8, cy + 5, 90, 10, "FAN", P["muted"], P["panel"], 1, 0)
        text_font(self.panel, cx + 62, cy + 24, 80, 10, "LIGHT", P["muted"], P["panel"], 1, 0)
        for index, ((rect, _action), (num, label)) in enumerate(zip(_NAV_RECTS, _NAV_LABELS)):
            x, y, w, h = rect
            active = index == 0
            if active:
                fill(self.panel, x, y, w, h, P["accent"])
                text_font(self.panel, x + 8, y + 4, 50, 10, num, P["bg"], P["accent"], 1, 0)
                text_font(self.panel, x, y + 21, w, 14, label, P["bg"], P["accent"], 1, 1)
            else:
                fill(self.panel, x, y, w, h, P["panel"])
                fill(self.panel, x, y, w, 1, P["grid"])
                fill(self.panel, x, y + h - 1, w, 1, P["grid"])
                fill(self.panel, x, y, 1, h, P["grid"])
                fill(self.panel, x + w - 1, y, 1, h, P["grid"])
                text_font(self.panel, x + 8, y + 4, 50, 10, num, P["muted"], P["panel"], 1, 0)
                text_font(self.panel, x, y + 21, w, 14, label, P["text"], P["panel"], 1, 1)
            fill(self.panel, x + w - 14, y + 7, 6, 6, P["accent"] if active else P["grid"])

    def _sync_values(self) -> None:
        readings = heater_readouts(self.state, chamber_title_chars=18)
        colors = (P["nozzle"], P["bed"], P["chamber"])
        for index, reading in enumerate(readings):
            x = _CARD_XS[index]
            self._text.set(
                self.panel,
                f"card:title:{reading.key}",
                x + 8,
                _CARD_Y + 7,
                112,
                10,
                reading.title.upper(),
                P["muted"],
                P["panel"],
                1,
                0,
            )
            value = reading.current
            if reading.has_target:
                value = f"{reading.current}/{reading.target}"
            color = reading.color if reading.color is not None else P["muted"]
            self._text.set(
                self.panel,
                f"card:{reading.key}",
                x + 8,
                _CARD_Y + 20,
                _CARD_W - 16,
                22,
                value,
                color,
                P["panel"],
                2,
                0,
            )
            fraction = int(round(max(0.0, min(1.0, reading.power)) * 12))
            if self._bars_state.get(reading.key) != fraction:
                self._bars_state[reading.key] = fraction
                for block in range(12):
                    fill(
                        self.panel,
                        x + 8 + block * 11,
                        _CARD_Y + 52,
                        8,
                        10,
                        colors[index] if block < fraction else P["grid"],
                    )
        fan = max(0.0, min(1.0, self.state.fans.get("fan", 0.0)))
        percent = int(round(fan * 100))
        self._text.set(
            self.panel,
            "fan:value",
            390,
            145,
            74,
            10,
            f"{percent}%",
            P["text"],
            P["panel"],
            1,
            2,
        )
        if self._fan_state != percent:
            self._fan_state = percent
            cx, cy = 354, 178
            fill(self.panel, cx - 18, cy - 18, 36, 36, P["panel"])
            from ...ui.draw import circle

            circle(self.panel, cx, cy, 18, P["text"])
            circle(self.panel, cx, cy, 15, P["panel"])
            angle = -math.pi / 2 + (percent / 100.0) * 2 * math.pi
            line(
                self.panel,
                cx,
                cy,
                int(cx + math.cos(angle) * 8),
                int(cy + math.sin(angle) * 8),
                P["accent"],
            )
        light = bool(self.state.lights_on)
        if self._light_state != light:
            self._light_state = light
            x, y, w, h = 382, 176, 80, 18
            bg = P["text"] if light else P["panel"]
            fg = P["bg"] if light else P["text"]
            fill(self.panel, x, y, w, h, bg)
            text_font(self.panel, x, y + 4, w, 12, "ON" if light else "OFF", fg, bg, 1, 1)
        status = self.state.print_state.upper() or "IDLE"
        if self._status_state != status:
            self._status_state = status
            fill(self.panel, 350, 8, 80, 30, P["text"])
            fill(self.panel, 438, 10, 26, 26, P["accent"])
            fill(self.panel, 446, 18, 10, 10, P["text"])
            text_font(self.panel, 350, 16, 80, 14, status, P["bg"], P["text"], 1, 2)

    def _graph_spec(self):
        return _GRAPH_SPEC

    def _hotspots(self) -> List[Tuple[Tuple[int, int, int, int], str]]:
        spots: List[Tuple[Tuple[int, int, int, int], str]] = []
        for index, action in enumerate(("nozzle", "bed", "chamber")):
            spots.append(((_CARD_XS[index], _CARD_Y, _CARD_W, _CARD_H), action))
        spots.append((_CONTROL_RECT, "fan"))
        spots.append(((350, 6, 122, 34), "wifi"))
        spots.extend(_NAV_RECTS)
        return spots
