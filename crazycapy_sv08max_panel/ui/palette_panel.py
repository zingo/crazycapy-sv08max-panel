"""Panel proxy that remaps canvas colour arguments for derived themes."""

from __future__ import annotations

from typing import Dict, Optional

from ..panel.protocol import TERM

_COLOR_INDEX = {
    "fill": 4,
    "line": 4,
    "draw": 4,
    "cir": 3,
    "cirs": 3,
}


def _map_int(value: str, color_map: Dict[int, int]) -> str:
    try:
        original = int(value)
    except ValueError:
        return value
    return str(color_map.get(original, original))


def map_command_text(text: str, color_map: Dict[int, int]) -> str:
    if not color_map:
        return text
    if text.startswith("xstr "):
        body = text[5:]
        quote = body.find(',"')
        if quote >= 0:
            fields = body[:quote].split(",")
            if len(fields) >= 7:
                fields[5] = _map_int(fields[5], color_map)
                fields[6] = _map_int(fields[6], color_map)
                return "xstr " + ",".join(fields) + body[quote:]
        return text
    if " " in text:
        command, args = text.split(" ", 1)
        index = _COLOR_INDEX.get(command)
        if index is not None:
            fields = args.split(",")
            if len(fields) > index:
                fields[index] = _map_int(fields[index], color_map)
                return f"{command} {','.join(fields)}"
        return text
    for suffix in (".pco=", ".bco="):
        if suffix in text:
            name, value = text.split(suffix, 1)
            return f"{name}{suffix}{_map_int(value, color_map)}"
    return text


class PalettePanel:
    def __init__(self, panel, color_map: Optional[Dict[int, int]] = None) -> None:
        self._panel = panel
        self._color_map: Dict[int, int] = dict(color_map or {})

    def __getattr__(self, name: str):
        return getattr(self._panel, name)

    def set_color_map(self, color_map: Optional[Dict[int, int]]) -> None:
        self._color_map = dict(color_map or {})

    def send(self, data: bytes) -> bool:
        if not self._color_map:
            return self._panel.send(data)
        parts = data.split(TERM)
        mapped = []
        for part in parts[:-1]:
            text = part.decode("latin-1")
            mapped.append(map_command_text(text, self._color_map).encode("latin-1") + TERM)
        if parts[-1]:
            text = parts[-1].decode("latin-1")
            mapped.append(map_command_text(text, self._color_map).encode("latin-1"))
        return self._panel.send(b"".join(mapped))
