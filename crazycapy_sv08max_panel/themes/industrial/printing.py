"""Industrial printing dashboard with thumbnail preview."""

from __future__ import annotations

from dataclasses import replace
from typing import List, Optional, Tuple

from ...compat.sv08max.pages import Page
from ...ui.draw import fill, text_font
from .. import load_theme_palette, theme_for_package
from ..shared.custom_common import CustomPrintingBase, draw_button_box, heater_readouts
from ..shared.move_glyphs import draw_move_icon
from ..shared.print_preview import PrintPreview
from .move import CUBE_STYLE

P = load_theme_palette(theme_for_package(__package__))
_PREVIEW_CARD = (8, 74, 160, 184)
_PREVIEW_RECT = (16, 96, 144, 148)
_PREVIEW_STYLE = replace(
    CUBE_STYLE,
    grid_local=True,
    fit_floor=True,
    projection="orca",
    padding=3,
)
_CARD_XS = (172, 273, 374)
_CARD_Y = 120
_CARD_W = 98
_CARD_H = 48
_BAR_RECT = (262, 78, 206, 16)
_KEYS = (
    ((172, 180, 55, 48), "pause", "PAUSE"),
    ((230, 180, 55, 48), "operate", "ADJUST"),
    ((288, 180, 64, 48), "filament", "FILAMENT"),
    ((355, 180, 55, 48), "fan", "FAN"),
    ((413, 180, 55, 48), "stop", "STOP"),
)


def _log_line(text: str, limit: int = 46) -> str:
    value = " ".join(text.split())
    if len(value) > limit:
        return value[: limit - 1] + "."
    return value


def _key_glyph(action: str, paused: bool) -> str | None:
    if action == "pause":
        return "play" if paused else "pause"
    if action == "operate":
        return "adjust"
    if action == "filament":
        return "extruder"
    if action == "fan":
        return "fan"
    return None


def _draw_glyph(panel, glyph: str, x: int, w: int, y: int) -> None:
    size = 20 if glyph == "fan" else 16
    top = y + (4 if size == 20 else 6)
    draw_move_icon(panel, glyph, x + (w - size) // 2, top, P["text"])


def _draw_key(
    panel,
    rect: Tuple[int, int, int, int],
    action: str,
    label: str,
    paused: bool,
) -> None:
    x, y, w, h = rect
    if action == "stop":
        draw_button_box(
            panel,
            rect,
            label,
            bg=P["accent"],
            border=P["accent"],
            color=P["bg"],
            height=16,
        )
        return
    fill(panel, x, y, w, h, P["panel"])
    fill(panel, x, y, w, 1, P["grid"])
    fill(panel, x, y + h - 1, w, 1, P["grid"])
    fill(panel, x, y, 1, h, P["grid"])
    fill(panel, x + w - 1, y, 1, h, P["grid"])
    glyph = _key_glyph(action, paused)
    if glyph is not None:
        _draw_glyph(panel, glyph, x, w, y)
    text_font(panel, x + 2, y + 28, w - 4, 12, label, P["text"], P["panel"], 1, 1)


class PrintingScreen(CustomPrintingBase):
    page = Page.PRINTING

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._preview = PrintPreview(self.panel, self.state, _PREVIEW_RECT, _PREVIEW_STYLE)
        self._pause_icon_state: Optional[bool] = None

    def reset(self) -> None:
        super().reset()
        self._bar_pct = -1
        self._preview.reset()
        self._pause_icon_state = None

    def _draw_card(
        self,
        rect: Tuple[int, int, int, int],
        number: str,
        title: str,
    ) -> None:
        x, y, w, h = rect
        fill(self.panel, x, y, w, h, P["panel"])
        fill(self.panel, x, y, w, 1, P["grid"])
        fill(self.panel, x, y + h - 1, w, 1, P["grid"])
        fill(self.panel, x, y, 1, h, P["grid"])
        fill(self.panel, x + w - 1, y, 1, h, P["grid"])
        if number:
            fill(self.panel, x + 8, y + 5, 2, 9, P["accent"])
            text_font(
                self.panel,
                x + 14,
                y + 4,
                22,
                10,
                number,
                P["accent"],
                P["panel"],
                1,
                0,
            )
        text_font(
            self.panel,
            x + 36 if number else x + 8,
            y + 4,
            w - (44 if number else 16),
            10,
            title,
            P["muted"],
            P["panel"],
            1,
            0,
        )

    def _draw_chrome(self) -> None:
        fill(self.panel, 0, 0, 480, 272, P["bg"])
        fill(self.panel, 0, 0, 480, 40, P["text"])
        text_font(self.panel, 12, 3, 260, 20, "SV08 MAX", P["bg"], P["text"], 2, 0)
        text_font(
            self.panel,
            12,
            23,
            260,
            10,
            "PRINT JOB CONTROL",
            P["muted"],
            P["text"],
            1,
            0,
        )
        fill(self.panel, 446, 7, 26, 26, P["accent"])
        fill(self.panel, 454, 15, 10, 10, P["text"])
        fill(self.panel, 0, 38, 480, 2, P["accent"])

        fill(self.panel, 8, 46, 464, 22, P["panel"])
        fill(self.panel, 8, 46, 464, 1, P["grid"])
        fill(self.panel, 8, 67, 464, 1, P["grid"])
        fill(self.panel, 8, 46, 1, 22, P["grid"])
        fill(self.panel, 471, 46, 1, 22, P["grid"])

        self._draw_card(_PREVIEW_CARD, "01", "PRINT TELEMETRY")

        fill(self.panel, *_BAR_RECT, P["plot_bg"])
        fill(self.panel, _BAR_RECT[0], _BAR_RECT[1], _BAR_RECT[2], 1, P["grid"])
        fill(self.panel, _BAR_RECT[0], _BAR_RECT[1] + _BAR_RECT[3] - 1, _BAR_RECT[2], 1, P["grid"])
        fill(self.panel, _BAR_RECT[0], _BAR_RECT[1], 1, _BAR_RECT[3], P["grid"])
        fill(self.panel, _BAR_RECT[0] + _BAR_RECT[2] - 1, _BAR_RECT[1], 1, _BAR_RECT[3], P["grid"])
        for x in _CARD_XS:
            self._draw_card((x, _CARD_Y, _CARD_W, _CARD_H), "", "")
        paused = self.state.print_state == "paused"
        self._pause_icon_state = paused
        for (x, y, w, h), action, label in _KEYS:
            _draw_key(self.panel, (x, y, w, h), action, label, paused)

    def _sync_values(self) -> None:
        state = self.state
        self._preview.sync()
        percent = int(round(max(0.0, min(100.0, state.progress))))
        self._text.set(
            self.panel,
            "progress:pct",
            176,
            74,
            80,
            22,
            f"{percent}%",
            P["accent"],
            P["bg"],
            2,
            0,
        )
        if self._bar_pct != percent:
            self._bar_pct = percent
            blocks = 17
            filled = int(round(blocks * percent / 100.0))
            for block in range(blocks):
                bx = 266 + block * 12
                fill(
                    self.panel,
                    bx,
                    81,
                    10,
                    10,
                    P["accent"] if block < filled else P["grid"],
                )
        self._text.set(
            self.panel,
            "progress:layer",
            176,
            104,
            120,
            10,
            f"LAYER {state.layer_current} / {state.layer_total}"
            if state.layer_total
            else "LAYER -",
            P["text"],
            P["bg"],
            1,
            0,
        )
        elapsed = state.print_duration
        total = state.estimated_total or state.total_duration
        eta = max(0.0, total - elapsed) if total else 0.0
        self._text.set(
            self.panel,
            "progress:eta",
            300,
            104,
            86,
            10,
            f"ETA {int(round(eta / 60))}m",
            P["text"],
            P["bg"],
            1,
            0,
        )
        speed = state.print_speed / 60.0 * state.print_speed_factor
        self._text.set(
            self.panel,
            "progress:speed",
            392,
            104,
            76,
            10,
            f"{int(round(speed))} mm/s",
            P["chamber"],
            P["bg"],
            1,
            2,
        )
        readings = heater_readouts(state, chamber_title_chars=18)
        colors = (P["nozzle"], P["bed"], P["chamber"])
        for index, reading in enumerate(readings):
            x = _CARD_XS[index]
            self._text.set(
                self.panel,
                f"card:title:{reading.key}",
                x + 4,
                _CARD_Y + 2,
                _CARD_W - 8,
                12,
                reading.title.upper(),
                P["muted"],
                P["panel"],
                1,
                0,
            )
            value = f"{reading.current}/{reading.target}" if reading.has_target else reading.current
            color = reading.color if reading.color is not None else P["muted"]
            self._text.set(
                self.panel,
                f"card:{reading.key}",
                x + 6,
                _CARD_Y + 17,
                _CARD_W - 12,
                16,
                value,
                color,
                P["panel"],
                2,
                0,
            )
            for block in range(8):
                fill(
                    self.panel,
                    x + 6 + block * 11,
                    _CARD_Y + 39,
                    8,
                    6,
                    colors[index]
                    if block < round(max(0.0, min(1.0, reading.power)) * 8)
                    else P["grid"],
                )
        filetype = "-"
        if state.print_material:
            filetype = f"{state.print_material} / {state.print_layer_height:g}mm"
        self._text.set(
            self.panel,
            "filetype",
            350,
            50,
            116,
            14,
            filetype,
            P["muted"],
            P["panel"],
            1,
            2,
        )
        self._text.set(
            self.panel,
            "filename",
            14,
            50,
            330,
            14,
            state.filename or "-",
            P["text"],
            P["panel"],
            1,
            0,
        )
        status = state.print_state.upper() or "IDLE"
        self._text.set(
            self.panel,
            "header:status",
            330,
            12,
            100,
            14,
            status,
            P["bg"],
            P["text"],
            1,
            2,
        )
        paused = state.print_state == "paused"
        if self._pause_icon_state != paused:
            self._pause_icon_state = paused
            pause_rect = next(rect for rect, action, _label in _KEYS if action == "pause")
            x, y, w, h = pause_rect
            fill(self.panel, x + 1, y + 1, w - 2, 27, P["panel"])
            glyph = "play" if paused else "pause"
            _draw_glyph(self.panel, glyph, x, w, y)
        pause_label = "RESUME" if paused else "PAUSE"
        self._text.set(
            self.panel,
            "key:pause",
            172,
            208,
            55,
            12,
            pause_label,
            P["text"],
            P["panel"],
            1,
            1,
        )
        fan = max(0.0, min(1.0, state.fans.get("fan", 0.0)))
        self._text.set(
            self.panel,
            "key:fan",
            355,
            208,
            55,
            12,
            f"FAN {int(round(fan * 100))}%",
            P["text"],
            P["panel"],
            1,
            1,
        )
        log_entries = ([""] * 3 + list(state.gcode_log))[-3:]
        for row, entry in enumerate(log_entries):
            text = _log_line(entry) if entry else " "
            color = P["text"] if row == 2 and entry else P["muted"]
            self._text.set(
                self.panel,
                f"log:{row}",
                172,
                233 + row * 12,
                300,
                12,
                text,
                color,
                P["bg"],
                1,
                0,
            )

    def _hotspots(self) -> List[Tuple[Tuple[int, int, int, int], str]]:
        spots: List[Tuple[Tuple[int, int, int, int], str]] = []
        for index, action in enumerate(("nozzle", "bed", "chamber")):
            spots.append(((_CARD_XS[index], _CARD_Y, _CARD_W, _CARD_H), action))
        for rect, action, _label in _KEYS:
            spots.append((rect, action))
        return spots
