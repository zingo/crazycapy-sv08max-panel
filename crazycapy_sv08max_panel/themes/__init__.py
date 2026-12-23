"""Theme overrides for screen modules."""

from __future__ import annotations

import importlib
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_THEME_RE = re.compile(r"^[A-Za-z0-9_]+$")
_THEMES_DIR = Path(__file__).resolve().parent
_PACKAGE = __package__ or "crazycapy_sv08max_panel.themes"


def normalize_theme(value: str) -> str:
    name = str(value or "").strip()
    if not name or name.lower() == "stock":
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
            or not _THEME_RE.match(path.name)
        ):
            continue
        try:
            has_page = any(
                entry.is_file()
                and entry.suffix == ".py"
                and entry.name != "__init__.py"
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


def load_overlay_style(theme: str):
    name = normalize_theme(theme)
    if name == "stock":
        return None
    candidate_file = _THEMES_DIR / name / "common" / "overlays.py"
    if not candidate_file.is_file():
        return None
    candidate = f"{_PACKAGE}.{name}.common.overlays"
    try:
        module = importlib.import_module(candidate)
    except Exception:
        return None
    return getattr(module, "OVERLAY_STYLE", None)


def load_screen_class(
    module_name: str,
    class_name: str,
    theme: str,
    fallbacks: Optional[Dict[str, str]] = None,
):
    name = normalize_theme(theme)
    if name != "stock":
        candidate_file = _THEMES_DIR / name / f"{module_name}.py"
        if not candidate_file.is_file():
            if fallbacks is not None:
                fallbacks[class_name] = f'no "{name}" version'
        else:
            candidate = f"{_PACKAGE}.{name}.{module_name}"
            try:
                module = importlib.import_module(candidate)
            except Exception:
                if fallbacks is not None:
                    fallbacks[class_name] = (
                        f'"{name}/{module_name}" import failed'
                    )
            else:
                cls = getattr(module, class_name, None)
                if cls is not None:
                    return cls
                if fallbacks is not None:
                    fallbacks[class_name] = (
                        f'"{name}/{module_name}" missing {class_name}'
                    )
    base = importlib.import_module(f"crazycapy_sv08max_panel.screens.{module_name}")
    return getattr(base, class_name)
