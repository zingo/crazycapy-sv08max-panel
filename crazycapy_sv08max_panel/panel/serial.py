"""Serial transport for the TJC panel."""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from typing import Optional

import serial

from .protocol import TERM, PanelEvent, parse_packets, raw

log = logging.getLogger(__name__)

JUNK = b"DRAKJHSUYDGBNCJHGJKSHBDN" + TERM


class Panel:
    def __init__(
        self,
        port: str,
        baud: int,
        events: "asyncio.Queue[PanelEvent]",
        fast_baud: Optional[int] = None,
    ) -> None:
        self.port = port
        self.baud = baud
        self.fast_baud = fast_baud or 0
        self._events = events
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._ser: Optional[serial.Serial] = None
        self._current_baud = baud
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        if self._thread is not None:
            return
        self._loop = loop
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _wait(self, seconds: float) -> bool:
        return not self._stop.wait(seconds)

    def _connect(self, ser: serial.Serial, rate: int) -> bool:
        try:
            ser.baudrate = rate
            if not self._wait(0.05):
                return False
            ser.reset_input_buffer()
            ser.write(JUNK)
            ser.flush()
            if not self._wait(0.12):
                return False
            ser.reset_input_buffer()
            for _ in range(3):
                if self._stop.is_set():
                    return False
                ser.write(raw("connect"))
                ser.flush()
                deadline = time.monotonic() + 0.6
                buffer = b""
                while time.monotonic() < deadline:
                    if self._stop.is_set():
                        return False
                    chunk = ser.read(256)
                    if chunk:
                        buffer += chunk
                        if b"comok" in buffer:
                            return True
                if not self._wait(0.15):
                    return False
        except Exception as exc:
            log.warning("panel: connect at %d failed: %s", rate, exc)
        return False

    def _handshake(self, ser: serial.Serial) -> int:
        base = self.baud
        fast = self.fast_baud
        if self._connect(ser, base):
            self._current_baud = base
        elif fast > 0 and fast != base and self._connect(ser, fast):
            self._current_baud = fast
            log.info("panel: connected at fast %d baud", fast)
            return fast
        else:
            raise RuntimeError("panel did not answer connect handshake")

        if fast <= 0 or fast == base:
            log.info("panel: connected at %d baud", base)
            return base

        log.info("panel: switching from %d to %d baud", base, fast)
        self._current_baud = fast
        ser.write(raw(f"baud={fast}"))
        ser.flush()
        if not self._wait(0.20):
            raise RuntimeError("panel: stopped during baud switch")
        if self._connect(ser, fast):
            log.info("panel: fast baud %d active", fast)
            return fast

        log.warning("panel: fast baud %d failed; restoring %d", fast, base)
        try:
            ser.baudrate = fast
            ser.write(raw(f"baud={base}"))
            ser.flush()
            self._wait(0.20)
        except Exception as exc:
            log.warning("panel: fallback baud command failed: %s", exc)
        if self._connect(ser, base):
            self._current_baud = base
            log.warning("panel: staying at %d baud", base)
            return base
        raise RuntimeError("panel lost after fast baud switch")

    def _restore_base(self, ser: serial.Serial) -> None:
        rate = self._current_baud or self.baud
        try:
            ser.baudrate = rate
            ser.write(raw("sendxy=0"))
            if rate != self.baud:
                ser.write(raw(f"baud={self.baud}"))
            ser.flush()
            time.sleep(0.20)
            ser.baudrate = self.baud
            log.info("panel: restored %d baud", self.baud)
        except Exception as exc:
            log.warning("panel: restore %d baud failed: %s", self.baud, exc)
        finally:
            self._current_baud = self.baud

    def _reader(self) -> None:
        while not self._stop.is_set():
            try:
                ser = serial.Serial(
                    self.port, self.baud, timeout=0.1, write_timeout=2
                )
            except Exception as exc:  # serial.SerialException and friends
                log.warning("panel: open %s failed: %s", self.port, exc)
                self._stop.wait(1.0)
                continue

            try:
                current = self._handshake(ser)
                ser.write(raw("bkcmd=0"))
                ser.write(raw("sendxy=1"))
                ser.flush()
                with self._lock:
                    self._ser = ser
                log.info("panel: opened %s at %d baud", self.port, current)
                buffer = b""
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
                log.warning("panel: serial failed: %s", exc)
            finally:
                with self._lock:
                    self._ser = None
                try:
                    self._restore_base(ser)
                finally:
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
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            if self._thread.is_alive():
                log.warning("panel: reader did not stop in time")
                with self._lock:
                    ser = self._ser
                if ser is not None:
                    try:
                        ser.close()
                    except Exception:
                        pass
        with self._lock:
            ser = self._ser
        if ser is not None:
            try:
                ser.close()
            except Exception:
                pass
