"""Tiny runtime state and autodetection for the stock SV08 Max PLR flow."""

from __future__ import annotations

import json
import logging
import math
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .moonraker.state import PrinterState

log = logging.getLogger(__name__)

DEFAULT_STATE_PATH = "/home/sovol/printer_data/config/crazycapy-plr.state"
DEFAULT_GCODE_MOVE_PATH = "/home/sovol/klipper/klippy/extras/gcode_move.py"
DEFAULT_PLR_SCRIPT_PATH = "/home/sovol/plr.sh"
DEFAULT_CLEAR_PLR_SCRIPT_PATH = "/home/sovol/clear_plr.sh"
DEFAULT_HEIGHT_PATH = "/home/sovol/sovol_plr_height"
STATE_PATH_ENV = "CRAZYCAPY_SV08MAX_PANEL_PLR_STATE"
GCODE_MOVE_PATH_ENV = "CRAZYCAPY_SV08MAX_PANEL_GCODE_MOVE"
PLR_SCRIPT_PATH_ENV = "CRAZYCAPY_SV08MAX_PANEL_PLR_SCRIPT"
CLEAR_PLR_SCRIPT_PATH_ENV = "CRAZYCAPY_SV08MAX_PANEL_CLEAR_PLR_SCRIPT"
HEIGHT_PATH_ENV = "CRAZYCAPY_SV08MAX_PANEL_PLR_HEIGHT"
MAX_STATE_BYTES = 4096
MAX_HEIGHT_BYTES = 16384
MAX_PATCH_BYTES = 1024 * 1024

CLEAR_SCRIPT = "clear_last_file\nRUN_SHELL_COMMAND CMD=clear_plr"


@dataclass
class PlrState:
    interrupted: bool = False
    z: float = 0.0
    e: float = 0.0
    absolute_extrude: bool = True


def state_path() -> Path:
    return Path(
        os.environ.get(STATE_PATH_ENV, DEFAULT_STATE_PATH)
    ).expanduser()


def gcode_move_path() -> Path:
    return Path(
        os.environ.get(GCODE_MOVE_PATH_ENV, DEFAULT_GCODE_MOVE_PATH)
    ).expanduser()


def plr_script_path() -> Path:
    return Path(
        os.environ.get(PLR_SCRIPT_PATH_ENV, DEFAULT_PLR_SCRIPT_PATH)
    ).expanduser()


def clear_plr_script_path() -> Path:
    return Path(
        os.environ.get(
            CLEAR_PLR_SCRIPT_PATH_ENV, DEFAULT_CLEAR_PLR_SCRIPT_PATH
        )
    ).expanduser()


def height_path() -> Path:
    return Path(
        os.environ.get(HEIGHT_PATH_ENV, DEFAULT_HEIGHT_PATH)
    ).expanduser()


def _read_text_limited(path: Path, max_bytes: int) -> Optional[str]:
    try:
        size = path.stat().st_size
        if size <= 0 or size > max_bytes:
            return None
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None


def _number(value: object, default: float = 0.0) -> float:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def _optional_flag(value: object) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and math.isfinite(value):
        return value != 0
    return None


def _optional_number(value: object) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def load_state(path: Path) -> PlrState:
    content = _read_text_limited(path, MAX_STATE_BYTES)
    if content is None:
        return PlrState()
    try:
        data = json.loads(content)
    except (ValueError, TypeError):
        return PlrState()
    if not isinstance(data, dict):
        return PlrState()
    interrupted = _optional_flag(data.get("i"))
    z = _optional_number(data.get("z"))
    e = _optional_number(data.get("e"))
    absolute = _optional_flag(data.get("a"))
    if (
        interrupted is None
        or z is None
        or e is None
        or absolute is None
    ):
        return PlrState()
    return PlrState(interrupted, z, e, absolute)


def save_state(state: PlrState, path: Path) -> bool:
    payload = {
        "i": int(state.interrupted),
        "z": round(state.z, 3),
        "e": round(state.e, 3),
        "a": int(state.absolute_extrude),
    }
    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
    temp = path.with_name(f".{path.name}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with temp.open("w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    except OSError as exc:
        log.warning("plr: could not save %s: %s", path, exc)
        try:
            temp.unlink()
        except OSError:
            pass
        return False
    return True


def patch_available(path: Path) -> bool:
    content = _read_text_limited(path, MAX_PATCH_BYTES)
    if content is None:
        return False
    return "sovol_plr_height" in content


def scripts_available(plr_script: Path, clear_script: Path) -> bool:
    for path in (plr_script, clear_script):
        try:
            stat = path.stat()
        except OSError:
            return False
        if not path.is_file() or stat.st_size <= 0 or stat.st_size > MAX_PATCH_BYTES:
            return False
        if not os.access(path, os.R_OK):
            return False
        try:
            result = subprocess.run(
                ["bash", "-n", str(path)],
                capture_output=True,
                timeout=2,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        if result.returncode != 0:
            return False
    return True


def height_problem(path: Path) -> Optional[str]:
    content = _read_text_limited(path, MAX_HEIGHT_BYTES)
    if content is None:
        return "missing or unreadable"
    try:
        data = json.loads(content)
    except (ValueError, TypeError):
        return "invalid JSON"
    if not isinstance(data, dict):
        return "invalid data"
    z = _number(data.get("Z"), float("nan"))
    if not math.isfinite(z):
        return "invalid Z"
    commandline = data.get("commandline")
    if not isinstance(commandline, str) or not commandline.strip():
        return "missing command line"
    return None


def strip_plr_prefix(filename: str) -> str:
    value = str(filename or "")
    marker = "plr/"
    index = value.find(marker)
    if index < 0:
        return value
    return value[index + len(marker) :]


class PlrController:
    def __init__(
        self,
        state_file: Optional[Path] = None,
        gcode_move_file: Optional[Path] = None,
        plr_script_file: Optional[Path] = None,
        clear_script_file: Optional[Path] = None,
        plr_height_file: Optional[Path] = None,
    ) -> None:
        self.state_path = state_file or state_path()
        self.gcode_move_path = gcode_move_file or gcode_move_path()
        self.plr_script_path = plr_script_file or plr_script_path()
        self.clear_script_path = clear_script_file or clear_plr_script_path()
        self.height_path = plr_height_file or height_path()
        self.params = load_state(self.state_path)
        self.enabled = False
        self._detected = False
        self._active_print = False
        self._cancel_requested = False
        self._last_z: Optional[float] = None

    def detect(self, state: PrinterState) -> None:
        if self._detected or state.klippy_state != "ready":
            return
        self._detected = True
        patched = patch_available(self.gcode_move_path)
        scripts = scripts_available(
            self.plr_script_path, self.clear_script_path
        )
        self.enabled = bool(state.has_plr and patched and scripts)
        log.info(
            "plr: enabled=%s (macros=%s, patched_klipper=%s, scripts=%s)",
            self.enabled,
            state.has_plr,
            patched,
            scripts,
        )
        if self.enabled:
            self.params = load_state(self.state_path)

    def pending_prompt(self, state: PrinterState) -> bool:
        self.detect(state)
        return bool(
            self.enabled
            and self.params.interrupted
            and state.klippy_state == "ready"
            and state.print_state == "standby"
        )

    def _save(self) -> None:
        save_state(self.params, self.state_path)

    @staticmethod
    def _position(state: PrinterState) -> tuple[float, float, bool]:
        position = state.gcode_position
        z = position[2] if len(position) > 2 else 0.0
        e = position[3] if len(position) > 3 else 0.0
        return z, e, state.absolute_extrude

    def sync(self, state: PrinterState) -> List[str]:
        self.detect(state)
        if not self.enabled or state.klippy_state != "ready":
            return []
        commands: List[str] = []
        active_print_state = state.print_state in ("printing", "paused")
        if active_print_state:
            if self._cancel_requested:
                return []
            if not self._active_print:
                self._active_print = True
                z, e, absolute = self._position(state)
                self.params = PlrState(True, z, e, absolute)
                self._last_z = z
                self._save()
                commands.append("save_last_file")
                return commands
            if state.print_state == "printing":
                z, e, absolute = self._position(state)
                changed = (
                    self._last_z is None
                    or abs(z - self._last_z) > 1e-9
                )
                if changed:
                    self.params.z = z
                    self.params.e = e
                    self.params.absolute_extrude = absolute
                    self.params.interrupted = True
                    self._last_z = z
                    self._save()
            return commands

        if self._active_print:
            self._active_print = False
            self._cancel_requested = False
            self._last_z = None
            if self.params.interrupted:
                self.params.interrupted = False
                self._save()
                commands.append(CLEAR_SCRIPT)
        elif self._cancel_requested:
            self._cancel_requested = False
        return commands

    def clear_prompt(self) -> List[str]:
        if not self.enabled:
            return []
        self._cancel_requested = False
        if self.params.interrupted:
            self.params.interrupted = False
            self._save()
        return [CLEAR_SCRIPT]

    def request_cancel(self, state: PrinterState) -> List[str]:
        self.detect(state)
        if not self.enabled:
            return []
        self._cancel_requested = True
        if self.params.interrupted:
            self.params.interrupted = False
            self._save()
        return [CLEAR_SCRIPT]

    def resume_error(self) -> Optional[str]:
        if not self.enabled:
            return "PLR is not enabled"
        if not patch_available(self.gcode_move_path):
            return "PLR support missing"
        if not scripts_available(self.plr_script_path, self.clear_script_path):
            return "PLR scripts unavailable"
        if not (
            math.isfinite(self.params.z)
            and math.isfinite(self.params.e)
        ):
            return "invalid saved state"
        return height_problem(self.height_path)

    def resume_script(self) -> str:
        state = self.params
        script = f"G92 E{state.e:.3f}"
        if not state.absolute_extrude:
            script += "\nM83"
        script += f"\nRESUME_INTERRUPTED Z_HEIGHT={state.z:.3f}"
        return script
