"""Configuration loading."""

from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Union

from .chamber import ChamberSelection, normalize_selection

try:
    import tomllib
except ModuleNotFoundError:  # Python < 3.11
    try:
        import tomli as tomllib
    except ModuleNotFoundError as exc:  # pragma: no cover
        raise RuntimeError(
            "Python 3.9/3.10 need 'tomli' installed (see requirements.txt)"
        ) from exc

log = logging.getLogger(__name__)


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
    )
    return config


def theme_file_mtime(path: str | Path) -> Optional[int]:
    try:
        return Path(path).stat().st_mtime_ns
    except OSError:
        return None


def _backup_path(path: str | Path) -> Path:
    target = Path(path)
    return target.with_name(f"{target.name}.bak")


def _load_ui_dict(path: str | Path) -> Optional[dict]:
    for candidate in (Path(path), _backup_path(path)):
        try:
            content = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        try:
            data = tomllib.loads(content)
        except Exception:
            continue
        ui = data.get("ui")
        if isinstance(ui, dict):
            return ui
    return None


def _existing_settings_text(path: str | Path) -> str:
    for candidate in (Path(path), _backup_path(path)):
        try:
            content = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        try:
            tomllib.loads(content)
        except Exception:
            continue
        return content
    return ""


def _atomic_write(target: Path, content: str) -> bool:
    temp = target.with_name(f".{target.name}.tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with temp.open("w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
        os.sync()
    except OSError:
        try:
            temp.unlink()
        except OSError:
            pass
        return False
    return True


def _write_settings_file(path: str | Path, content: str) -> bool:
    target = Path(path)
    if not _atomic_write(target, content):
        return False
    backup = _backup_path(target)
    if not _atomic_write(backup, content):
        log.warning("config: could not write backup %s", backup)
    return True


_SETTING_COMMENT_PREFIXES: Dict[str, tuple[str, ...]] = {
    "theme": ("# Available themes:", "# UI theme"),
    "chamber_display": ("# Chamber card:",),
    "language": ("# UI language",),
    "ignored_errors": ("# Error messages containing",),
}


def _setting_comments(key: str) -> List[str]:
    if key == "theme":
        from .themes import available_themes

        names = [
            "stock",
            *[name for name in available_themes() if name != "stock"],
        ]
        return [
            f"# Available themes: {', '.join(names)}",
            "# UI theme used by the panel (also selectable in Setup -> Theme).",
        ]
    if key == "chamber_display":
        return [
            '# Chamber card: "auto", "heater", or a list of up to 2 '
            "temperature sensor names."
        ]
    if key == "language":
        return ['# UI language code, for example "en".']
    if key == "ignored_errors":
        return [
            "# Error messages containing any of these strings are ignored."
        ]
    return []


def _is_managed_comment(line: str) -> bool:
    return any(
        line.startswith(prefix)
        for prefixes in _SETTING_COMMENT_PREFIXES.values()
        for prefix in prefixes
    )


def _update_ui_settings(
    path: str | Path,
    updates: Dict[str, str],
) -> bool:
    existing = _existing_settings_text(path)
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
            while lines and not lines[0].strip():
                lines = lines[1:]
    known = set(updates) | set(_SETTING_COMMENT_PREFIXES)
    out: List[str] = []
    section = ""
    has_ui = False
    ui_start = 0
    ui_end: Optional[int] = None
    seen: Dict[str, bool] = {key: False for key in known}
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if section == "ui" and ui_end is None:
                ui_end = len(out)
            section = stripped[1:-1].strip()
            if section == "ui":
                has_ui = True
                ui_start = len(out)
            out.append(line)
            continue
        if section == "ui":
            if _is_managed_comment(stripped):
                continue
            matched: Optional[str] = None
            for key in known:
                if re.match(rf"^\s*{re.escape(key)}\s*=", line):
                    matched = key
                    break
            if matched is not None:
                if seen[matched]:
                    continue
                seen[matched] = True
                out.extend(_setting_comments(matched))
                if matched in updates:
                    out.append(f"{matched} = {updates[matched]}")
                else:
                    out.append(line)
                continue
        out.append(line)
    if section == "ui" and ui_end is None:
        ui_end = len(out)
    missing = [(key, value) for key, value in updates.items() if not seen[key]]
    if missing:
        insert_lines: List[str] = []
        for key, value in missing:
            insert_lines.extend(_setting_comments(key))
            insert_lines.append(f"{key} = {value}")
        if not has_ui:
            if out and out[-1].strip():
                out.append("")
            out.append("[ui]")
            out.extend(insert_lines)
        else:
            insert_at = ui_end if ui_end is not None else len(out)
            while insert_at > ui_start + 1 and not out[insert_at - 1].strip():
                insert_at -= 1
            out[insert_at:insert_at] = insert_lines
    content = "\n".join([*_THEME_FILE_HEADER, "", *out]) + "\n"
    return _write_settings_file(path, content)


def ensure_ui_settings_file(
    path: str | Path,
    *,
    theme: str,
    chamber_display: Union[str, List[str]],
    language: str,
    ignored_errors: List[str],
) -> bool:
    existing = _load_ui_dict(path) or {}
    updates: Dict[str, str] = {}
    if "theme" not in existing:
        updates["theme"] = json.dumps(str(theme))
    if "chamber_display" not in existing:
        updates["chamber_display"] = json.dumps(
            normalize_selection(chamber_display)
        )
    if "language" not in existing:
        updates["language"] = json.dumps(str(language))
    if "ignored_errors" not in existing:
        updates["ignored_errors"] = json.dumps(
            [
                str(item).strip()
                for item in ignored_errors
                if isinstance(item, str) and item.strip()
            ]
        )
    if not updates:
        return True
    return _update_ui_settings(path, updates)


def load_theme_file(path: str | Path) -> Optional[str]:
    ui = _load_ui_dict(path)
    if ui is None:
        return None
    theme = ui.get("theme")
    if isinstance(theme, str) and theme.strip():
        return theme.strip()
    return None


def save_theme_file(path: str | Path, theme: str) -> bool:
    return _update_ui_settings(path, {"theme": json.dumps(theme)})


def load_chamber_display(path: str | Path) -> ChamberSelection:
    ui = _load_ui_dict(path)
    if ui is None:
        return "auto"
    return normalize_selection(ui.get("chamber_display"))


def save_chamber_display(
    path: str | Path, selection: Union[str, List[str]]
) -> bool:
    normalized = normalize_selection(selection)
    ui = _load_ui_dict(path)
    if (
        ui is not None
        and "chamber_display" in ui
        and normalize_selection(ui.get("chamber_display")) == normalized
    ):
        return True
    return _update_ui_settings(
        path, {"chamber_display": json.dumps(normalized)}
    )


def load_language_file(path: str | Path) -> Optional[str]:
    ui = _load_ui_dict(path)
    if ui is None:
        return None
    language = ui.get("language")
    if isinstance(language, str) and language.strip():
        return language.strip()
    return None


def save_language_file(path: str | Path, language: str) -> bool:
    value = str(language).strip()
    if not value:
        return False
    ui = _load_ui_dict(path)
    if ui is not None and ui.get("language") == value:
        return True
    return _update_ui_settings(path, {"language": json.dumps(value)})


def load_ignored_errors_file(path: str | Path) -> Optional[List[str]]:
    ui = _load_ui_dict(path)
    if ui is None or "ignored_errors" not in ui:
        return None
    value = ui.get("ignored_errors")
    if isinstance(value, list):
        return [
            str(item)
            for item in value
            if isinstance(item, str) and item.strip()
        ]
    return None


def save_ignored_errors_file(
    path: str | Path, errors: List[str]
) -> bool:
    normalized = [
        str(item).strip()
        for item in errors
        if isinstance(item, str) and item.strip()
    ]
    ui = _load_ui_dict(path)
    if ui is not None and ui.get("ignored_errors") == normalized:
        return True
    return _update_ui_settings(
        path, {"ignored_errors": json.dumps(normalized)}
    )
