"""TJC/Nextion command encoding and return-data parsing.

Commands are terminated with three 0xFF bytes. Touch/component return packets
are small fixed-size records; the keyboard string record is variable length.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Tuple, Union

TERM = b"\xff\xff\xff"

# Fixed return-data lengths (including the 3-byte terminator).
_FIXED_LENGTHS = {
    0x66: 5,  # current page
    0x67: 9,  # raw touch X/Y + event
    0x68: 9,  # raw touch X/Y + event (sleep)
    0x71: 8,  # page, component, value low, value high
}


def _cmd(text: str) -> bytes:
    return text.encode("utf-8") + TERM


def _escape(value: str) -> str:
    # Nextion strings do not have a robust backslash escape; avoid both.
    return str(value).replace("\\", "/").replace('"', "'")


def page(page_id: int) -> bytes:
    return _cmd(f"page {page_id}")


def text(obj: str, value: object) -> bytes:
    return _cmd(f'{obj}.txt="{_escape(str(value))}"')


def text_lines(obj: str, lines: Iterable[str]) -> bytes:
    value = "\\r".join(_escape(str(line)) for line in lines)
    return _cmd(f'{obj}.txt="{value}"')


def number(obj: str, value: int) -> bytes:
    return _cmd(f"{obj}.val={value}")


def add(obj: str, channel: int, value: int) -> bytes:
    return _cmd(f"add {obj},{channel},{value}")


def visibility(obj: str, state: int) -> bytes:
    return _cmd(f"vis {obj},{state}")


def touch_enabled(obj: str, state: int) -> bytes:
    return _cmd(f"tsw {obj},{state}")


def color(obj: str, value: int) -> bytes:
    return _cmd(f"{obj}.pco={value}")


def alpha(obj: str, value: int) -> bytes:
    return _cmd(f"{obj}.aph={value}")


def font(obj: str, value: int) -> bytes:
    return _cmd(f"{obj}.font={value}")


def picture(obj: str, value: int) -> bytes:
    return _cmd(f"{obj}.picc={value}")


def beep(ms: int = 100) -> bytes:
    return _cmd(f"beep {int(ms)}")


def raw(command: str) -> bytes:
    return _cmd(command)


@dataclass(frozen=True)
class ComponentEvent:
    page: int
    component: int
    pressed: bool


@dataclass(frozen=True)
class PageEvent:
    page: int


@dataclass(frozen=True)
class TouchEvent:
    x: int
    y: int
    pressed: bool

    def valid(self, width: int = 480, height: int = 272) -> bool:
        return 0 <= self.x < width and 0 <= self.y < height


@dataclass(frozen=True)
class SliderEvent:
    page: int
    component: int
    first: int
    second: int

    @property
    def value(self) -> int:
        return (self.second << 8) | self.first


@dataclass(frozen=True)
class TextEvent:
    text: str


PanelEvent = Union[ComponentEvent, PageEvent, TouchEvent, SliderEvent, TextEvent]


def _parse_fixed(packet: bytes) -> PanelEvent:
    code = packet[0]
    if code == 0x65:
        return ComponentEvent(packet[1], packet[2], packet[3] == 0x01)
    if code == 0x66:
        return PageEvent(packet[1])
    if code in (0x67, 0x68):
        x = (packet[1] << 8) | packet[2]
        y = (packet[3] << 8) | packet[4]
        return TouchEvent(x, y, packet[5] == 0x01)
    if code == 0x71:
        return SliderEvent(packet[1], packet[2], packet[3], packet[4])
    raise AssertionError(f"unhandled fixed packet 0x{code:02x}")


def parse_packets(buffer: bytes) -> Tuple[List[PanelEvent], bytes]:
    """Split a serial buffer into events and an unconsumed remainder."""
    events: List[PanelEvent] = []
    data = buffer

    while data:
        code = data[0]

        # Some TFT firmware sends 0x65 without the event byte:
        #   65 page widget FF FF FF
        # Other firmware sends the documented 7-byte form:
        #   65 page widget event FF FF FF
        if code == 0x65:
            if len(data) < 6:
                break
            if data[3:6] == TERM:
                events.append(ComponentEvent(data[1], data[2], True))
                data = data[6:]
                continue
            if len(data) < 7:
                break
            if data[4:7] == TERM:
                events.append(ComponentEvent(data[1], data[2], data[3] == 0x01))
                data = data[7:]
                continue
            data = data[1:]
            continue

        if code in _FIXED_LENGTHS:
            length = _FIXED_LENGTHS[code]
            if len(data) < length:
                break
            packet = data[:length]
            if packet[-3:] != TERM:
                # Not aligned; drop one byte and resynchronise.
                data = data[1:]
                continue
            events.append(_parse_fixed(packet))
            data = data[length:]
            continue

        if code == 0x70:
            end = data.find(TERM)
            if end < 0:
                # The stock keyboard sends 0x70 + header + text without a
                # terminator; the serial read boundary ends the packet.
                payload = data[1:]
                data = b""
            else:
                payload = data[1:end]
                data = data[end + 3 :]
            if payload and payload[0] < 0x20:
                payload = payload[1:]
            payload = payload.rstrip(b"\x00")
            events.append(TextEvent(payload.decode("utf-8", "replace")))
            continue

        # ACKs (0x01), errors and unknown codes: consume to terminator.
        end = data.find(TERM)
        if end < 0:
            if len(data) > 64:
                data = data[-2:]
            break
        data = data[end + 3 :]

    return events, data
