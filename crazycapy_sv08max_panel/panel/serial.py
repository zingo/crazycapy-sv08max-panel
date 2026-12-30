"""Serial transport for the TJC panel."""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from typing import Optional, Tuple

import serial

from .. import __version__
from ..moonraker.state import PrinterState
from ..system_info import local_demon_info, local_klipper_info
from ..theme import rgb565
from .protocol import TERM, PanelEvent, parse_packets, raw, visibility
from .protocol import page as page_command

log = logging.getLogger(__name__)

JUNK = b"DRAKJHSUYDGBNCJHGJKSHBDN" + TERM
_BG = rgb565(12, 24, 29)
_PANEL = rgb565(24, 41, 47)
_BORDER = rgb565(64, 112, 126)
_ACCENT = rgb565(80, 205, 230)
_TEXT = rgb565(238, 245, 248)
_MUTED = rgb565(146, 175, 185)


class Panel:
    def __init__(
        self,
        port: str,
        baud: int,
        events: "asyncio.Queue[PanelEvent]",
        fast_baud: Optional[int] = None,
        state: Optional[PrinterState] = None,
    ) -> None:
        self.port = port
        self.baud = baud
        self.fast_baud = fast_baud or 0
        self._events = events
        self.state = state
        self._splash_active = False
        self._splash_shown = False
        self._splash_info: Optional[Tuple[str, str, str]] = None
        self._local_versions: Optional[Tuple[str, str, bool, str]] = None
        self._local_ready = threading.Event()
        self._local_started = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._ser: Optional[serial.Serial] = None
        self._current_baud = baud
        self._lock = threading.Lock()
        self._session = 0
        self._writes = 0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        if self._thread is not None:
            return
        self._loop = loop
        self._start_local_detection()
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _start_local_detection(self) -> None:
        if self._local_started:
            return
        self._local_started = True

        klipper_name = "Klipper"
        klipper_version = ""
        demon_installed = False
        demon_version = ""

        def detect_klipper() -> None:
            nonlocal klipper_name, klipper_version
            klipper_name, klipper_version = local_klipper_info()

        def detect_demon() -> None:
            nonlocal demon_installed, demon_version
            demon_installed, demon_version = local_demon_info()

        def detect() -> None:
            try:
                threads = [
                    threading.Thread(target=detect_klipper, daemon=True),
                    threading.Thread(target=detect_demon, daemon=True),
                ]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
                self._local_versions = (
                    klipper_name,
                    klipper_version,
                    demon_installed,
                    demon_version,
                )
            finally:
                self._local_ready.set()

        threading.Thread(target=detect, daemon=True).start()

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

    @staticmethod
    def _splash_safe(value: str) -> str:
        return (
            value.replace("\\", "/")
            .replace('"', "'")
            .encode("ascii", "replace")
            .decode("ascii")
        )

    def _local_info(self) -> Tuple[str, str, bool, str]:
        self._start_local_detection()
        self._local_ready.wait(0.3)
        return self._local_versions or ("Klipper", "", False, "")

    def _splash_lines(self) -> Tuple[str, str, str]:
        state = self.state
        theme = (state.ui_theme if state is not None else "") or "dark"
        klipper_name, klipper_version, demon_installed, demon_version = (
            self._local_info()
        )
        if state is not None:
            if state.klipper_version.strip():
                klipper_version = state.klipper_version.strip()
                klipper_name = (
                    "Kalico"
                    if "kalico" in klipper_version.lower()
                    else "Klipper"
                )
            if state.demon_version.strip():
                demon_version = state.demon_version.strip()
            if state.has_demon:
                demon_installed = True
        if not klipper_version:
            klipper_text = f"{klipper_name}: ..."
        else:
            klipper_text = f"{klipper_name}: {klipper_version}"
        if demon_version:
            demon_text = f"Demon Tools: {demon_version}"
        elif demon_installed:
            demon_text = "Demon Tools: installed"
        else:
            demon_text = "Demon Tools: not installed"
        return (
            f"Panel v{__version__} | Theme: {theme}",
            klipper_text,
            demon_text,
        )

    def _splash_colors(self) -> Tuple[int, int, int, int, int, int]:
        from .. import themes

        theme = (self.state.ui_theme if self.state is not None else "") or "dark"
        try:
            palette = themes.load_theme_palette(theme)
        except Exception:
            palette = {}
        return (
            palette.get("bg", _BG),
            palette.get("panel", _PANEL),
            palette.get("border", _BORDER),
            palette.get("accent", _ACCENT),
            palette.get("text", _TEXT),
            palette.get("muted", _MUTED),
        )

    def _splash_info_commands(self) -> bytes:
        bg, _panel, _border, _accent, text, muted = self._splash_colors()
        version_text, klipper_text, demon_text = self._splash_lines()
        return b"".join(
            (
                raw(
                    f'xstr 20,130,440,18,2,{text},{bg},1,1,1,'
                    f'"{self._splash_safe(version_text)}"'
                ),
                raw(
                    f'xstr 20,164,440,16,1,{muted},{bg},1,1,1,'
                    f'"{self._splash_safe(klipper_text)}"'
                ),
                raw(
                    f'xstr 20,190,440,16,1,{muted},{bg},1,1,1,'
                    f'"{self._splash_safe(demon_text)}"'
                ),
            )
        )

    def _splash_full_commands(self) -> bytes:
        bg, panel, border, accent, _text, _muted = self._splash_colors()
        return b"".join(
            (
                raw("bkcmd=0"),
                raw("sendxy=1"),
                page_command(1),
                visibility("t0", 0),
                raw(f"fill 0,0,480,272,{bg}"),
                raw(f"fill 8,8,464,40,{panel}"),
                raw(f"fill 8,8,464,1,{border}"),
                raw(f"fill 8,47,464,1,{border}"),
                raw(f"fill 8,8,1,40,{border}"),
                raw(f"fill 471,8,1,40,{border}"),
                raw(
                    f'xstr 12,15,456,24,2,{accent},{panel},1,1,1,'
                    '"Crazy Capy SV08Max Panel"'
                ),
                raw(
                    f'xstr 20,92,440,24,2,{accent},{bg},1,1,1,'
                    '"Starting..."'
                ),
                self._splash_info_commands(),
            )
        )

    def _show_startup_screen(self, ser: serial.Serial) -> None:
        commands = self._splash_full_commands()
        try:
            ser.write(commands)
            ser.flush()
        except Exception as exc:
            log.debug("panel: startup screen failed: %s", exc)
            return
        self._splash_info = self._splash_lines()
        self._splash_active = True

    def show_startup_screen(self) -> bool:
        if not self._splash_shown:
            return False
        commands = self._splash_full_commands()
        with self._lock:
            ser = self._ser
            if ser is None:
                return False
            try:
                ser.write(commands)
                ser.flush()
            except Exception as exc:
                log.debug("panel: startup screen failed: %s", exc)
                return False
            self._splash_info = self._splash_lines()
            self._splash_active = True
            return True

    def update_splash(self) -> None:
        if not self._splash_active:
            return
        info = self._splash_lines()
        if info == self._splash_info:
            return
        with self._lock:
            ser = self._ser
            if ser is None or not self._splash_active:
                return
            try:
                ser.write(self._splash_info_commands())
                ser.flush()
            except Exception as exc:
                log.debug("panel: splash update failed: %s", exc)
                return
            self._splash_info = info

    @property
    def splash_active(self) -> bool:
        return self._splash_active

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

        if not self._splash_shown:
            self._show_startup_screen(ser)
            self._splash_shown = True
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
                    self._session += 1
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

    @property
    def session(self) -> int:
        with self._lock:
            return self._session

    @property
    def write_count(self) -> int:
        with self._lock:
            return self._writes

    def send(self, data: bytes) -> bool:
        with self._lock:
            self._splash_active = False
            ser = self._ser
            if ser is None:
                return False
            try:
                ser.write(data)
                self._writes += 1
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
