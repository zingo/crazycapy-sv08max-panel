"""Configuration loading."""

from __future__ import annotations

import os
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
