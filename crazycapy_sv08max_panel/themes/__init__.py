"""Theme overrides for screen modules."""

from __future__ import annotations

import importlib
import logging
import re
from dataclasses import replace
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple, cast

from ..theme import DEFAULT_HEAT_PALETTE, HeatPalette

_THEME_RE = re.compile(r"^[A-Za-z0-9_]+$")
_RESERVED_THEME_NAMES = {"stock", "shared"}
_THEMES_DIR = Path(__file__).resolve().parent
_PACKAGE = __package__ or "crazycapy_sv08max_panel.themes"
log = logging.getLogger(__name__)


def normalize_theme(value: str) -> str:
    name = str(value or "").strip()
    if not name or name.lower() in _RESERVED_THEME_NAMES:
        return "stock"
    if not _THEME_RE.match(name):
        return "stock"
    return name


def available_themes() -> List[str]:
    themes = set()
    try:
        paths = list(_THEMES_DIR.iterdir())
    except OSError:
        return ["stock"]
    for path in paths:
        if (
            not path.is_dir()
            or path.name.startswith("_")
            or path.name in _RESERVED_THEME_NAMES
            or not _THEME_RE.match(path.name)
        ):
            continue
        try:
            has_page = any(
                entry.is_file() and entry.suffix == ".py" and entry.name != "__init__.py"
                for entry in path.iterdir()
            )
        except OSError:
            has_page = False
        if has_page:
            themes.add(path.name)
    return ["stock", *sorted(themes)]


def resolve_theme_info(value: str) -> Tuple[str, Optional[str]]:
    raw = str(value or "").strip()
    name = normalize_theme(raw)
    if not raw or raw.lower() == "stock":
        return "stock", None
    if name == "stock":
        return "stock", f"invalid theme {raw!r}, using stock"
    if name not in available_themes():
        return "stock", f"unknown theme {raw!r}, using stock"
    return name, None


def resolve_theme(value: str) -> str:
    return resolve_theme_info(value)[0]


def theme_for_package(package: str) -> str:
    parts = package.split(".")
    return parts[-2] if len(parts) >= 2 and parts[-1] == "common" else parts[-1]


def _load_theme_metadata(theme: str):
    name = normalize_theme(theme)
    if name == "stock":
        return None
    candidate_file = _THEMES_DIR / name / "theme.py"
    if not candidate_file.is_file():
        return None
    candidate = f"{_PACKAGE}.{name}.theme"
    try:
        return importlib.import_module(candidate)
    except Exception as exc:
        log.warning("theme: metadata load failed for %s: %s", name, exc)
        return None


def theme_chain(theme: str) -> List[str]:
    name = normalize_theme(theme)
    if name == "stock":
        return []
    chain: List[str] = []
    seen = set()
    current = name
    while current != "stock" and current not in seen:
        seen.add(current)
        chain.append(current)
        metadata = _load_theme_metadata(current)
        base = normalize_theme(getattr(metadata, "BASE", "")) if metadata else "stock"
        if base == "stock" or base == current:
            break
        current = base
    return chain


_DARK_PALETTE_ROLES = {
    "bg": "BG",
    "panel": "PANEL",
    "panel_dark": "PANEL_DARK",
    "header": "HEADER",
    "border": "BORDER",
    "text": "TEXT",
    "muted": "MUTED",
    "accent": "ACCENT",
    "grid": "GRID",
    "plot_bg": "PLOT_BG",
    "button_bg": "BUTTON_BG",
    "button_active": "BUTTON_ACTIVE",
    "icon_muted": "ICON_MUTED",
    "heater_bg": "HEATER_BG",
    "track": "TRACK",
    "stop_bg": "STOP_BG",
    "stop_border": "STOP_BORDER",
    "warning": "WARNING",
    "nozzle": "NOZZLE_COLOR",
    "bed": "BED_COLOR",
    "chamber": "CHAMBER_COLOR",
}


def _default_palette() -> Dict[str, int]:
    from .dark.common import style as dark

    return {key: int(getattr(dark, attribute)) for key, attribute in _DARK_PALETTE_ROLES.items()}


def _raw_palette(theme: str) -> Mapping[str, int]:
    metadata = _load_theme_metadata(theme)
    palette = getattr(metadata, "PALETTE", None) if metadata else None
    if isinstance(palette, Mapping):
        return cast(Mapping[str, int], palette)
    return {}


def load_theme_palette(theme: str) -> Dict[str, int]:
    palette = _default_palette()
    for owner in reversed(theme_chain(theme)):
        for key, value in _raw_palette(owner).items():
            palette[str(key)] = int(value)
    return palette


def _layer_color_map(owner: str, parent_palette: Dict[str, int]) -> Dict[int, int]:
    layer: Dict[int, int] = {}
    for key, value in _raw_palette(owner).items():
        name = str(key)
        if name in parent_palette:
            layer[int(parent_palette[name])] = int(value)
    metadata = _load_theme_metadata(owner)
    explicit = getattr(metadata, "COLOR_MAP", None) if metadata else None
    if explicit:
        for source, target in explicit.items():
            layer[int(source)] = int(target)
    return layer


def load_theme_color_map(theme: str) -> Dict[int, int]:
    chain = list(reversed(theme_chain(theme)))
    combined: Dict[int, int] = {}
    palette = _default_palette()
    for owner in chain:
        current_palette = dict(palette)
        for key, value in _raw_palette(owner).items():
            current_palette[str(key)] = int(value)
        layer = _layer_color_map(owner, palette)
        palette = current_palette
        if layer:
            combined = {source: layer.get(mapped, mapped) for source, mapped in combined.items()}
            for source, target in layer.items():
                combined.setdefault(source, target)
    return combined


_HEAT_PALETTE_FIELDS = (
    "off",
    "target_idle",
    "heating_near",
    "heating_far",
    "heat_stops",
)


def load_heat_palette(theme: str) -> Optional[HeatPalette]:
    palette = DEFAULT_HEAT_PALETTE
    found = False
    for owner in reversed(theme_chain(theme)):
        metadata = _load_theme_metadata(owner)
        value = getattr(metadata, "HEAT_PALETTE", None) if metadata else None
        if isinstance(value, HeatPalette):
            palette = value
            found = True
        elif isinstance(value, Mapping):
            overrides = {key: value[key] for key in _HEAT_PALETTE_FIELDS if key in value}
            if overrides:
                palette = replace(palette, **overrides)
                found = True
    return palette if found else None


def load_overlay_style(theme: str):
    for owner in theme_chain(theme):
        candidate_file = _THEMES_DIR / owner / "common" / "overlays.py"
        if not candidate_file.is_file():
            continue
        candidate = f"{_PACKAGE}.{owner}.common.overlays"
        try:
            module = importlib.import_module(candidate)
        except Exception as exc:
            log.warning("theme: overlay load failed for %s: %s", owner, exc)
            continue
        style = getattr(module, "OVERLAY_STYLE", None)
        if style is not None:
            return style
    return None


_active_theme = "stock"


def set_active_theme(theme: str) -> None:
    global _active_theme
    _active_theme = normalize_theme(theme)


def get_active_theme() -> str:
    return _active_theme


def load_nav_module(theme: Optional[str] = None):
    name = normalize_theme(_active_theme if theme is None else theme)
    for owner in theme_chain(name):
        if owner == "dark":
            continue
        candidate_file = _THEMES_DIR / owner / "common" / "nav.py"
        if not candidate_file.is_file():
            continue
        candidate = f"{_PACKAGE}.{owner}.common.nav"
        try:
            module = importlib.import_module(candidate)
        except Exception as exc:
            log.warning("theme: nav load failed for %s: %s", owner, exc)
            continue
        return module
    return None


def load_active_nav():
    return load_nav_module(_active_theme)


def load_screen_class(
    module_name: str,
    class_name: str,
    theme: str,
    fallbacks: Optional[Dict[str, str]] = None,
):
    name = normalize_theme(theme)
    if name != "stock":
        chain = theme_chain(name)
        found_file = False
        for index, owner in enumerate(chain):
            candidate_file = _THEMES_DIR / owner / f"{module_name}.py"
            if not candidate_file.is_file():
                continue
            found_file = True
            candidate = f"{_PACKAGE}.{owner}.{module_name}"
            try:
                module = importlib.import_module(candidate)
            except Exception as exc:
                log.warning("theme: page load failed for %s/%s: %s", owner, module_name, exc)
                if index == 0 and fallbacks is not None:
                    fallbacks[class_name] = f'"{name}/{module_name}" import failed'
                continue
            cls = getattr(module, class_name, None)
            if cls is not None:
                return cls
            if index == 0 and fallbacks is not None:
                fallbacks[class_name] = f'"{name}/{module_name}" missing {class_name}'
        if not found_file and fallbacks is not None:
            fallbacks[class_name] = f'no "{name}" version'
    base = importlib.import_module(f"crazycapy_sv08max_panel.screens.{module_name}")
    return getattr(base, class_name)
