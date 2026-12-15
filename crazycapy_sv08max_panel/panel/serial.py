"""Serial transport for the TJC panel."""

from __future__ import annotations

import asyncio
import logging
import threading
from typing import Optional

import serial

from .protocol import PanelEvent, parse_packets, raw

log = logging.getLogger(__name__)


class Panel:
    def __init__(
        self, port: str, baud: int, events: "asyncio.Queue[PanelEvent]"
    ) -> None:
        self.port = port
        self.baud = baud
        self._events = events
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._ser: Optional[serial.Serial] = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        if self._thread is not None:
            return
        self._loop = loop
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _reader(self) -> None:
        while not self._stop.is_set():
            try:
                ser = serial.Serial(self.port, self.baud, timeout=0.1)
            except Exception as exc:  # serial.SerialException and friends
                log.warning("panel: open %s failed: %s", self.port, exc)
                self._stop.wait(1.0)
                continue

            with self._lock:
                self._ser = ser
            log.info("panel: opened %s", self.port)
            buffer = b""
            try:
                with self._lock:
                    ser.write(raw("bkcmd=0"))
                    ser.write(raw("sendxy=1"))
                while not self._stop.is_set():
                    chunk = ser.read(256)
                    if not chunk:
                        continue
                    log.debug("panel rx: %s", chunk.hex())
                    events, buffer = parse_packets(buffer + chunk)
                    for event in events:
                        if self._loop is not None:
                            self._loop.call_soon_threadsafe(
                                self._events.put_nowait, event
                            )
            except Exception as exc:
                log.warning("panel: serial read failed: %s", exc)
            finally:
                with self._lock:
                    self._ser = None
                try:
                    ser.close()
                except Exception:
                    pass

            if not self._stop.is_set():
                self._stop.wait(1.0)

    def send(self, data: bytes) -> bool:
        with self._lock:
            ser = self._ser
            if ser is None:
                return False
            try:
                ser.write(data)
                return True
            except Exception as exc:
                log.warning("panel: write failed: %s", exc)
                return False

    def close(self) -> None:
        self._stop.set()
        with self._lock:
            ser = self._ser
        if ser is not None:
            try:
                ser.close()
            except Exception:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2.0)
