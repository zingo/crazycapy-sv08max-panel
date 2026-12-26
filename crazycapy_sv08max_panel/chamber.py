"""Temperature-sensor detection and chamber card selection."""

from __future__ import annotations

from typing import Iterable, List, Optional, Sequence, Tuple, Union

TEMP_SENSOR_PREFIXES = (
    "temperature_sensor ",
    "temperature_host ",
    "temperature_fan ",
    "temperature_generic ",
)
MAX_CHAMBER_SENSORS = 2
LONG_PRESS_SECONDS = 0.7

ChamberSelection = Union[str, List[str]]


def discover_temp_sensors(available: Iterable[str]) -> List[str]:
    return sorted(
        name for name in available if name.startswith(TEMP_SENSOR_PREFIXES)
    )


def sensor_label(name: str) -> str:
    label = str(name)
    for prefix in TEMP_SENSOR_PREFIXES:
        if label.startswith(prefix):
            label = label[len(prefix) :]
            break
    return label.replace("_", " ").strip() or str(name)


def normalize_selection(value: object) -> ChamberSelection:
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("auto", "heater"):
            return lowered
        return "auto"
    if isinstance(value, (list, tuple)):
        names: List[str] = []
        for item in value:
            if not isinstance(item, str):
                continue
            name = item.strip()
            if name and name not in names:
                names.append(name)
        return names[:MAX_CHAMBER_SENSORS]
    return "auto"


def auto_sensors(sensor_names: Sequence[str]) -> List[str]:
    chamber = [
        name
        for name in sensor_names
        if "chamber" in sensor_label(name).lower()
    ]
    if chamber:
        return chamber[:MAX_CHAMBER_SENSORS]
    preferred: List[str] = []
    for keyword in ("toolhead", "host"):
        for name in sensor_names:
            if keyword in sensor_label(name).lower() and name not in preferred:
                preferred.append(name)
                break
    if preferred:
        return preferred[:MAX_CHAMBER_SENSORS]
    return list(sensor_names[:MAX_CHAMBER_SENSORS])


def resolve_chamber_display(
    has_heater: bool,
    sensor_names: Sequence[str],
    selection: object,
) -> Tuple[str, List[str]]:
    available = list(dict.fromkeys(sensor_names))
    normalized = normalize_selection(selection)
    if isinstance(normalized, list):
        chosen = [name for name in normalized if name in available][:2]
        return "sensors", chosen
    if has_heater:
        return "heater", []
    return "sensors", auto_sensors(available)


def short_title(names: Sequence[str], max_chars: int) -> str:
    labels = [sensor_label(name) for name in names]
    if not labels:
        return _elide("Chamber", max_chars)
    if len(labels) == 1:
        title = labels[0]
    else:
        first = (labels[0].split() or [labels[0]])[0]
        second = (labels[1].split() or [labels[1]])[0]
        if first.lower() == second.lower():
            title = first
        else:
            title = f"{first[:4]}+{second[:4]}"
    return _elide(title, max_chars)


def format_temp(value: Optional[float]) -> str:
    if value is None:
        return "--"
    return str(int(round(value)))


def _elide(text: str, max_chars: int) -> str:
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars == 1:
        return text[:1]
    return text[: max_chars - 1].rstrip() + "."
