"""Configuration loading."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    try:
        import tomli as tomllib
    except ModuleNotFoundError as exc:  # pragma: no cover
        raise RuntimeError(
            "Python 3.9/3.10 need 'tomli' installed (see requirements.txt)"
        ) from exc


def default_theme_file() -> str:
    override = os.environ.get("CRAZYCAPY_SV08MAX_PANEL_THEME_FILE")
    if override:
        return override
    home = Path.home()
    sudo_user = os.environ.get("SUDO_USER")
    if sudo_user and sudo_user != "root":
        expanded = os.path.expanduser(f"~{sudo_user}")
        if expanded and not expanded.startswith("~"):
            home = Path(expanded)
    return str(home / "printer_data" / "config" / "crazycapy-sv08max-panel.cfg")


_THEME_LINE = re.compile(r"^\s*theme\s*=")
_THEME_FILE_HEADER = (
    "# CrazyCapy SV08 Max Panel settings",
    "# The panel app also updates this file when settings or the theme are changed in the app.",
    "# Reload before editing here, and edit settings in only one place at a time.",
)


@dataclass
class PanelConfig:
    port: str = "/dev/ttyS4"
    baud: int = 115200
    canvas_page: int = 1
    fast_baud: int = 512000


@dataclass
class MoonrakerConfig:
    url: str = "http://localhost:7125"
    websocket: str = "ws://localhost:7125/websocket"


@dataclass
class UiConfig:
    theme: str = "dark"
    theme_file: str = field(default_factory=default_theme_file)
    language: str = "en"
    error_auto_dismiss_sec: int = 8
    ignored_errors: List[str] = field(default_factory=list)
    pulse: bool = True
    pulse_rate_hz: float = 0.15
    pulse_amount: float = 0.07
    pulse_min_nozzle: float = 150.0
    pulse_min_bed: float = 50.0
    pulse_min_chamber: float = 40.0


@dataclass
class Config:
    panel: PanelConfig = field(default_factory=PanelConfig)
    moonraker: MoonrakerConfig = field(default_factory=MoonrakerConfig)
    ui: UiConfig = field(default_factory=UiConfig)


def load_config(path: Optional[str] = None) -> Config:
    if path is None:
        path = os.environ.get("CRAZYCAPY_SV08MAX_PANEL_CONFIG", "crazycapy-sv08max-panel.toml")
    config_path = Path(path).expanduser()
    if not config_path.exists():
        return Config()

    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    config = Config()

    panel = data.get("panel", {})
    fast_baud = int(panel.get("fast_baud", config.panel.fast_baud))
    if fast_baud == 921600:
        fast_baud = config.panel.fast_baud
    config.panel = PanelConfig(
        port=str(panel.get("port", config.panel.port)),
        baud=int(panel.get("baud", config.panel.baud)),
        canvas_page=int(panel.get("canvas_page", config.panel.canvas_page)),
        fast_baud=fast_baud,
    )

    moonraker = data.get("moonraker", {})
    config.moonraker = MoonrakerConfig(
        url=str(moonraker.get("url", config.moonraker.url)),
        websocket=str(moonraker.get("websocket", config.moonraker.websocket)),
    )

    ui = data.get("ui", {})
    config.ui = UiConfig(
        theme=str(ui.get("theme", config.ui.theme)),
        theme_file=str(ui.get("theme_file", config.ui.theme_file)),
        language=str(ui.get("language", config.ui.language)),
        error_auto_dismiss_sec=int(
            ui.get("error_auto_dismiss_sec", config.ui.error_auto_dismiss_sec)
        ),
        ignored_errors=list(ui.get("ignored_errors", [])),
        pulse=bool(ui.get("pulse", config.ui.pulse)),
        pulse_rate_hz=float(ui.get("pulse_rate_hz", config.ui.pulse_rate_hz)),
        pulse_amount=float(ui.get("pulse_amount", config.ui.pulse_amount)),
        pulse_min_nozzle=float(
            ui.get("pulse_min_nozzle", config.ui.pulse_min_nozzle)
        ),
        pulse_min_bed=float(ui.get("pulse_min_bed", config.ui.pulse_min_bed)),
        pulse_min_chamber=float(
            ui.get("pulse_min_chamber", config.ui.pulse_min_chamber)
        ),
    )
    return config


def theme_file_mtime(path: str | Path) -> Optional[int]:
    try:
        return Path(path).stat().st_mtime_ns
    except OSError:
        return None


def load_theme_file(path: str | Path) -> Optional[str]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        data = tomllib.loads(text)
    except Exception:
        return None
    ui = data.get("ui")
    if not isinstance(ui, dict):
        return None
    theme = ui.get("theme")
    if isinstance(theme, str) and theme.strip():
        return theme.strip()
    return None


def save_theme_file(path: str | Path, theme: str) -> bool:
    from .themes import available_themes

    names = ["stock", *[name for name in available_themes() if name != "stock"]]
    available = ", ".join(names)
    theme_comment = f"# Available themes: {available}"
    target = Path(path)
    try:
        existing = target.read_text(encoding="utf-8")
    except OSError:
        existing = ""
    lines = existing.splitlines()
    if lines and lines[0] == _THEME_FILE_HEADER[0]:
        header_end = 1
        while (
            header_end < len(_THEME_FILE_HEADER)
            and header_end < len(lines)
            and lines[header_end] == _THEME_FILE_HEADER[header_end]
        ):
            header_end += 1
        if header_end == len(_THEME_FILE_HEADER):
            lines = lines[header_end:]
    updated: List[str] = []
    in_ui = False
    has_ui = False
    found = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_ui = stripped == "[ui]"
            if in_ui:
                has_ui = True
        if in_ui and stripped.startswith("# Available themes:"):
            continue
        if in_ui and _THEME_LINE.match(line):
            if not found:
                updated.append(theme_comment)
                updated.append(f'theme = "{theme}"')
                found = True
            continue
        updated.append(line)
    if not found:
        if not has_ui:
            if updated and updated[-1].strip():
                updated.append("")
            updated.append("[ui]")
        updated.append(theme_comment)
        updated.append(f'theme = "{theme}"')
    content = "\n".join([*_THEME_FILE_HEADER, "", *updated]) + "\n"
    temp = target.with_name(f".{target.name}.tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temp.write_text(content, encoding="utf-8")
        os.replace(temp, target)
    except OSError:
        try:
            temp.unlink()
        except OSError:
            pass
        return False
    return True
