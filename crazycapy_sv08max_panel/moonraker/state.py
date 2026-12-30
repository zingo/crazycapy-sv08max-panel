"""Printer state built from Moonraker object updates."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

from ..chamber import (
    TEMP_SENSOR_PREFIXES,
    ChamberSelection,
    resolve_chamber_display,
    short_title,
)
from ..messages import MessageCenter
from ..prompt import Prompt, apply_prompt_line

if TYPE_CHECKING:
    from ..file_browser import Thumbnail


@dataclass
class Heater:
    temperature: float = 0.0
    target: float = 0.0
    power: float = 0.0


@dataclass
class PrinterState:
    extruder: Heater = field(default_factory=Heater)
    bed: Heater = field(default_factory=Heater)
    chamber: Optional[Heater] = None

    klippy_state: str = "startup"
    state_message: str = ""

    print_state: str = "standby"
    filename: str = ""
    print_thumbnail: Optional["Thumbnail"] = None
    print_object_height: float = 0.0
    print_object_min: Tuple[float, float] = (0.0, 0.0)
    print_object_max: Tuple[float, float] = (0.0, 0.0)
    print_material: str = ""
    print_layer_height: float = 0.0
    print_mesh_min: Tuple[float, float] = (0.0, 0.0)
    print_mesh_max: Tuple[float, float] = (0.0, 0.0)
    gcode_log: List[str] = field(default_factory=list)
    progress: float = 0.0
    message: str = ""
    print_duration: float = 0.0
    print_speed: float = 0.0
    print_speed_factor: float = 1.0
    flow_factor: float = 1.0
    z_offset: float = 0.0
    position: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    gcode_position: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    absolute_extrude: bool = True
    homed_axes: str = ""
    move_error: str = ""
    stop_status: str = ""
    has_demon: bool = False
    has_long_unload: bool = False
    has_quad_gantry_level: bool = False
    has_z_tilt: bool = False
    has_bed_mesh: bool = False
    has_resonance_tester: bool = False
    has_extruder: bool = False
    has_heater_bed: bool = False
    has_chamber_heater: bool = False
    has_plr: bool = False
    temp_sensor_objects: List[str] = field(default_factory=list)
    temp_sensors: Dict[str, float] = field(default_factory=dict)
    chamber_selection: ChamberSelection = "auto"
    klipper_version: str = ""
    moonraker_version: str = ""
    demon_version: str = ""
    latest_klipper_version: str = ""
    hostname: str = ""
    printer_name: str = ""
    ui_theme: str = ""
    language: str = "en"
    component_versions: Dict[str, str] = field(default_factory=dict)
    prompt: Prompt = field(default_factory=Prompt)
    messages: MessageCenter = field(default_factory=MessageCenter)
    display_message: str = ""
    total_duration: float = 0.0
    estimated_total: float = 0.0
    filament_used: float = 0.0
    layer_current: int = 0
    layer_total: int = 0
    filament_sensors: Dict[str, Tuple[bool, bool]] = field(default_factory=dict)
    filament_error: str = ""
    chamber_presets: Dict[str, int] = field(default_factory=dict)
    is_paused: bool = False
    idle_state: str = ""
    fake_print: bool = False
    fake_paused: bool = False
    dry_run: bool = False
    real_gcode: bool = False

    temp_ranges: Dict[str, Tuple[float, float]] = field(
        default_factory=lambda: {
            "extruder": (0.0, 300.0),
            "bed": (0.0, 100.0),
            "chamber": (0.0, 100.0),
        }
    )
    fans: Dict[str, float] = field(default_factory=dict)
    fan_objects: List[str] = field(default_factory=list)
    led_object: Optional[str] = None
    light_objects: List[str] = field(default_factory=list)
    light_states: Dict[str, bool] = field(default_factory=dict)
    lights_on: bool = False

    @property
    def remaining_time(self) -> float:
        return max(0.0, self.total_duration - self.print_duration)

    def light_targets(self) -> List[str]:
        if self.light_objects:
            return list(self.light_objects)
        return [self.led_object] if self.led_object else []

    def apply_filament_variables(self, data: dict) -> None:
        for material in ("PLA", "PETG", "ABS", "ASA", "TPU"):
            raw = data.get(f"{material.lower()}_max_chamber_temp")
            if raw is None:
                continue
            try:
                value = int(round(float(raw)))
            except (TypeError, ValueError):
                continue
            if value > 0:
                self.chamber_presets[material] = value

    def apply_config_settings(self, settings: dict) -> None:
        mapping = {
            "extruder": "extruder",
            "heater_bed": "bed",
            "heater_generic chamber_temp": "chamber",
        }
        for section_name, key in mapping.items():
            section = settings.get(section_name)
            if not isinstance(section, dict):
                continue
            low, high = self.temp_ranges[key]
            if "min_temp" in section:
                low = _number(section["min_temp"])
            if "max_temp" in section:
                high = _number(section["max_temp"])
            if high > low:
                self.temp_ranges[key] = (low, high)

    @property
    def display_name(self) -> str:
        return self.printer_name or self.hostname or "Printer"

    def temp_sensor_names(self) -> List[str]:
        names = list(self.temp_sensor_objects)
        for name in sorted(self.temp_sensors):
            if name not in names:
                names.append(name)
        return names

    def has_chamber(self) -> bool:
        return self.has_chamber_heater or self.chamber is not None

    def chamber_display_mode(self) -> Tuple[str, List[str]]:
        return resolve_chamber_display(
            self.has_chamber(),
            self.temp_sensor_names(),
            self.chamber_selection,
        )

    def chamber_display_title(self, max_chars: int) -> str:
        mode, names = self.chamber_display_mode()
        if mode == "heater" or not names:
            return "Chamber"
        return short_title(names, max_chars)

    def chamber_display_temperature(self) -> Optional[float]:
        mode, names = self.chamber_display_mode()
        if mode == "heater":
            return self.chamber.temperature if self.chamber is not None else None
        for name in names:
            if name in self.temp_sensors:
                return self.temp_sensors[name]
        return None

    def apply_printer_info(self, info: dict) -> None:
        version = str(info.get("software_version") or "").strip()
        if version:
            self.klipper_version = version
        hostname = str(info.get("hostname") or "").strip()
        if hostname:
            self.hostname = hostname

    def apply_printer_name(self, value: str) -> None:
        name = value.strip()
        if name:
            self.printer_name = name

    def apply_server_info(self, info: dict) -> None:
        version = str(info.get("moonraker_version") or "").strip()
        if version:
            self.moonraker_version = version

    def apply_update_status(self, data: dict) -> None:
        version_info = data.get("version_info")
        if not isinstance(version_info, dict):
            return
        versions: Dict[str, str] = {}
        demon: str = ""
        latest_klipper: str = ""
        for name, entry in version_info.items():
            if not isinstance(entry, dict):
                continue
            version = str(entry.get("full_version_string") or entry.get("version") or "").strip()
            if version:
                versions[str(name)] = version
            if name == "klipper":
                latest_klipper = str(entry.get("remote_version") or "").strip()
            if "demon" in str(name).lower():
                demon = version
        self.component_versions = versions
        if latest_klipper:
            self.latest_klipper_version = latest_klipper
        if demon:
            self.demon_version = demon
        if not self.klipper_version and "klipper" in versions:
            self.klipper_version = versions["klipper"]

    def _record_gcode_log(self, message: str) -> None:
        line = " ".join(message.strip().split())
        if not line:
            return
        for prefix in ("//", "echo:", "!!", "; "):
            if line.startswith(prefix):
                line = line[len(prefix) :].lstrip()
                break
        if not line or line.startswith("action:") or self.messages.is_ignored(line):
            return
        self.gcode_log.append(line)
        if len(self.gcode_log) > 16:
            del self.gcode_log[:-16]

    def apply_gcode_response(self, message: str) -> None:
        self._record_gcode_log(message)
        if apply_prompt_line(self.prompt, message):
            return
        line = message.strip()
        if line.startswith("!!") and "Move out of range" in line:
            self.move_error = line[2:].strip()
            return
        if line.startswith("!!"):
            payload = line[2:].strip()
            if "BED_CHECKER" in payload.upper() or "BED CHECKER" in payload.upper():
                self.messages.info(
                    payload,
                    "Demon",
                    timeout=5.0,
                    long_timeout=5.0,
                )
                return
            severity = _response_severity(payload)
            if severity == "info":
                self.messages.info(payload, "Klipper")
            elif severity == "error":
                self.messages.error(payload, "Klipper")
            else:
                self.messages.warning(payload, "Klipper")
        elif line.startswith("echo:"):
            self.messages.info(line[5:].strip(), "Klipper")
        elif line.startswith("//"):
            payload = line[2:].strip()
            if payload and not payload.startswith("action:"):
                self.messages.info(payload, "Klipper")

    def connection_lost(self, detail: str = "") -> None:
        text = "Moonraker connection lost"
        if detail:
            text = f"{text}: {detail}"
        self.messages.warning(text, "Moonraker")

    def connection_restored(self) -> None:
        self.messages.clear_source("Moonraker")

    def klippy_ready(self) -> None:
        self.klippy_state = "ready"
        self.messages.clear_source("Klipper")
        self.messages.clear_source("Connection")

    def klippy_shutdown(self) -> None:
        self.klippy_state = "shutdown"
        self.messages.error("Klipper shutdown", "Klipper", sticky=True)

    def klippy_disconnected(self) -> None:
        self.klippy_state = "disconnected"
        self.messages.warning("Moonraker lost the Klipper connection", "Klipper")

    def apply_update_response(self, data: dict) -> None:
        message = str(data.get("message") or "").strip()
        application = str(data.get("application") or "Update")
        if message:
            self.messages.info(f"{application}: {message}", "Update")

    def apply_announcement_update(self, data: dict) -> None:
        active = [
            entry
            for entry in data.get("entries") or []
            if isinstance(entry, dict) and not entry.get("dismissed")
        ]
        if not active:
            self.messages.clear_source("Announcement")
        for entry in active:
            if entry.get("priority") == "high":
                self.messages.warning(
                    str(entry.get("title") or "Moonraker announcement"),
                    "Announcement",
                )

    def clear_announcement(self) -> None:
        self.messages.clear_source("Announcement")

    def apply_sudo_alert(self, data: dict) -> None:
        requested = bool(data.get("sudo_requested", False))
        messages = data.get("sudo_messages") or []
        text = "; ".join(str(item) for item in messages if item)
        if requested:
            self.messages.error(text or "Moonraker requires sudo", "Sudo", sticky=True)
        else:
            self.messages.clear_source("Sudo")
            if text:
                self.messages.info(text, "Sudo")

    def apply_cpu_throttled(self, data: dict) -> None:
        flags = [str(item) for item in data.get("flags") or [] if item]
        if flags:
            self.messages.warning(", ".join(flags), "CPU")
        else:
            self.messages.clear_source("CPU")

    def apply_service_state(self, data: dict) -> None:
        for name, state in data.items():
            if not isinstance(state, dict):
                continue
            active = str(state.get("active_state", ""))
            source = f"Service {name}"
            if active in ("active", "activating"):
                self.messages.clear_source(source)
            elif active:
                detailed = f"{name}: {active}/{state.get('sub_state', '')}".strip("/")
                self.messages.warning(detailed, source)

    def apply_status(self, status: dict) -> None:
        extruder = status.get("extruder")
        if isinstance(extruder, dict):
            self.extruder = _update_heater(self.extruder, extruder)

        bed = status.get("heater_bed")
        if isinstance(bed, dict):
            self.bed = _update_heater(self.bed, bed)

        chamber = status.get("heater_generic chamber_temp")
        if isinstance(chamber, dict):
            self.chamber = _update_heater(self.chamber or Heater(), chamber)

        for name, value in status.items():
            if not isinstance(value, dict):
                continue
            if name.startswith(("filament_switch_sensor ", "filament_motion_sensor ")):
                enabled, detected = self.filament_sensors.get(name, (False, True))
                self.filament_sensors[name] = (
                    bool(value.get("enabled", enabled)),
                    bool(value.get("filament_detected", detected)),
                )
            if name == "fan" or name.startswith("fan_generic "):
                if "speed" in value:
                    self.fans[name] = _number(value["speed"])
            if name.startswith(TEMP_SENSOR_PREFIXES) and "temperature" in value:
                self.temp_sensors[name] = _number(value["temperature"])
            if name.startswith(("led ", "neopixel ", "dotstar ")) and "color_data" in value:
                targets = self.light_targets()
                if not targets or name in targets:
                    self.light_states[name] = _led_on(value["color_data"])
                    scope = targets or [name]
                    self.lights_on = any(self.light_states.get(target, False) for target in scope)
            if name == "gcode_macro _FILAMENT_VARIABLES":
                self.apply_filament_variables(value)

        webhooks = status.get("webhooks")
        if isinstance(webhooks, dict):
            old_state = self.klippy_state
            self.klippy_state = str(webhooks.get("state", self.klippy_state))
            self.state_message = str(webhooks.get("state_message", ""))
            if self.klippy_state in ("shutdown", "error"):
                self.messages.error(
                    self.state_message or f"Klipper {self.klippy_state}",
                    "Klipper",
                    sticky=True,
                )
            elif self.klippy_state == "ready" and old_state in ("shutdown", "error"):
                self.messages.clear_source("Klipper")

        toolhead = status.get("toolhead")
        if isinstance(toolhead, dict):
            self.homed_axes = str(toolhead.get("homed_axes", self.homed_axes))

        gcode_move = status.get("gcode_move")
        if isinstance(gcode_move, dict):
            position = gcode_move.get("position")
            if isinstance(position, list) and len(position) >= 3:
                self.position = (
                    _number(position[0]),
                    _number(position[1]),
                    _number(position[2]),
                )
            gcode_position = gcode_move.get("gcode_position")
            if isinstance(gcode_position, list) and len(gcode_position) >= 4:
                self.gcode_position = (
                    _number(gcode_position[0]),
                    _number(gcode_position[1]),
                    _number(gcode_position[2]),
                    _number(gcode_position[3]),
                )
            if "absolute_extrude" in gcode_move:
                self.absolute_extrude = bool(gcode_move["absolute_extrude"])
            if "speed" in gcode_move:
                self.print_speed = _number(gcode_move["speed"])
            if "speed_factor" in gcode_move:
                self.print_speed_factor = _number(gcode_move["speed_factor"])
            if "extrude_factor" in gcode_move:
                self.flow_factor = _number(gcode_move["extrude_factor"])
            homing = gcode_move.get("homing_origin")
            if isinstance(homing, list) and len(homing) >= 3:
                self.z_offset = _number(homing[2])

        bed_mesh = status.get("bed_mesh")
        if isinstance(bed_mesh, dict):
            mesh_min = bed_mesh.get("mesh_min")
            mesh_max = bed_mesh.get("mesh_max")
            if (
                isinstance(mesh_min, (list, tuple))
                and isinstance(mesh_max, (list, tuple))
                and len(mesh_min) >= 2
                and len(mesh_max) >= 2
            ):
                x0, y0 = _number(mesh_min[0]), _number(mesh_min[1])
                x1, y1 = _number(mesh_max[0]), _number(mesh_max[1])
                if x1 > x0 and y1 > y0:
                    self.print_mesh_min = (x0, y0)
                    self.print_mesh_max = (x1, y1)

        print_stats = status.get("print_stats")
        if isinstance(print_stats, dict):
            old_state = self.print_state
            old_message = self.message
            self.print_state = str(print_stats.get("state", self.print_state))
            self.filename = str(print_stats.get("filename", self.filename))
            self.message = str(print_stats.get("message", self.message))
            if self.print_state == "error" and (
                old_state != "error" or self.message != old_message
            ):
                self.messages.error(self.message or "Print error", "Print", sticky=True)
            elif old_state == "error":
                self.messages.clear_source("Print")
            elif self.message and self.message != old_message:
                self.messages.warning(self.message, "Print")
            if "print_duration" in print_stats:
                self.print_duration = _number(print_stats["print_duration"])
            if "total_duration" in print_stats:
                self.total_duration = _number(print_stats["total_duration"])
            if "filament_used" in print_stats:
                self.filament_used = _number(print_stats["filament_used"])
            info = print_stats.get("info")
            if isinstance(info, dict):
                self.layer_current = int(_number(info.get("current_layer", self.layer_current)))
                self.layer_total = int(_number(info.get("total_layer", self.layer_total)))

        pause = status.get("pause_resume")
        if isinstance(pause, dict):
            self.is_paused = bool(pause.get("is_paused", self.is_paused))

        idle = status.get("idle_timeout")
        if isinstance(idle, dict):
            self.idle_state = str(idle.get("state", self.idle_state))

        display = status.get("display_status")
        if isinstance(display, dict):
            if "message" in display:
                display_message = str(display.get("message") or "")
                if display_message != self.display_message:
                    self.display_message = display_message
                    if display_message:
                        self.messages.info(display_message, "Display")
                    else:
                        self.messages.clear_source("Display")
            if "progress" in display:
                try:
                    self.progress = max(0.0, min(100.0, float(display["progress"]) * 100.0))
                except (TypeError, ValueError):
                    pass

        if self.print_state == "printing" and not self.filament_error:
            for sensor, (enabled, detected) in self.filament_sensors.items():
                if enabled and not detected:
                    self.filament_error = (
                        "encoder" if sensor.startswith("filament_motion_sensor ") else "switch"
                    )
                    break

        if self.fake_print:
            self.print_state = "paused" if self.fake_paused else "printing"
            self.filename = self.filename or "FAKE_PRINT.gcode"
            self.progress = 42.0
            self.print_duration = 123.0
            self.total_duration = 300.0
            self.print_speed = 600.0
            self.is_paused = self.fake_paused


def _response_severity(text: str) -> str:
    lowered = text.lower()
    if any(mark in text for mark in ("✅", "✔", "OK:", "PASSED", "finished!")):
        return "info"
    if any(
        word in lowered
        for word in (
            "error",
            "failed",
            "failure",
            "fault",
            "shutdown",
            "thermal",
            "out of range",
            "unknown command",
            "cannot",
            "unable",
            "not found",
        )
    ):
        return "error"
    return "warning"


def _led_on(color_data: object) -> bool:
    if not isinstance(color_data, list):
        return False
    for row in color_data:
        if isinstance(row, (list, tuple)) and any(_number(value) > 0.0 for value in row):
            return True
    return False


def clamp_temperature(value: int, ranges: Dict[str, Tuple[float, float]], key: str) -> int:
    low, high = ranges.get(key, (0.0, 300.0))
    return max(int(round(low)), min(int(round(high)), int(value)))


def _update_heater(current: Heater, data: dict) -> Heater:
    temperature = current.temperature
    target = current.target
    power = current.power
    if "temperature" in data:
        temperature = _number(data["temperature"])
    if "target" in data:
        target = _number(data["target"])
    if "power" in data:
        power = _number(data["power"])
    return Heater(temperature, target, power)


def _number(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
