"""Host Wi-Fi control through NetworkManager (nmcli)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

FIELDS = "ACTIVE,SSID,SIGNAL,FREQ,SECURITY"


@dataclass(frozen=True)
class SavedWifi:
    uuid: str
    name: str
    active: bool


@dataclass(frozen=True)
class WifiNetwork:
    ssid: str
    signal: int
    frequency: int
    secure: bool
    active: bool

    @property
    def band(self) -> str:
        return "5G" if self.frequency >= 5000 else "2.4G"


def _split_escaped(line: str) -> List[str]:
    fields: List[str] = []
    current: List[str] = []
    escaped = False
    for char in line:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    if escaped:
        current.append("\\")
    fields.append("".join(current))
    return fields


def parse_wifi_list(output: str) -> List[WifiNetwork]:
    by_ssid: Dict[str, WifiNetwork] = {}
    for line in output.splitlines():
        fields = _split_escaped(line)
        if len(fields) < 5:
            continue
        active_text, ssid, signal_text, freq_text, security = fields[:5]
        ssid = ssid.strip()
        if not ssid or ssid == "--":
            continue
        try:
            signal = int(signal_text.strip() or "0")
        except ValueError:
            signal = 0
        freq_match = "".join(
            char for char in freq_text.split(" ", 1)[0] if char.isdigit()
        )
        frequency = int(freq_match) if freq_match else 0
        active = active_text.strip().lower() == "yes"
        secure = security.strip() not in ("", "--")
        network = WifiNetwork(
            ssid=ssid,
            signal=max(0, min(100, signal)),
            frequency=frequency,
            secure=secure,
            active=active,
        )
        existing = by_ssid.get(ssid)
        if existing is None or (active and not existing.active) or (
            active == existing.active and signal > existing.signal
        ):
            by_ssid[ssid] = network
    return sorted(
        by_ssid.values(),
        key=lambda network: (not network.active, -network.signal, network.ssid.lower()),
    )


def wifi_networks(rescan: bool = False) -> List[WifiNetwork]:
    command = ["nmcli", "-t", "-f", FIELDS, "dev", "wifi", "list"]
    if rescan:
        command.extend(["--rescan", "yes"])
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=20
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return parse_wifi_list(result.stdout)


def saved_wifi_connections() -> List[SavedWifi]:
    try:
        result = subprocess.run(
            ["nmcli", "-t", "-f", "UUID,NAME,TYPE,ACTIVE", "connection", "show"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    saved: List[SavedWifi] = []
    for line in result.stdout.splitlines():
        fields = _split_escaped(line)
        if len(fields) < 4:
            continue
        uuid, name, kind, active = fields[:4]
        if kind.strip() != "802-11-wireless" or not uuid.strip():
            continue
        saved.append(
            SavedWifi(
                uuid=uuid.strip(),
                name=name.strip(),
                active=active.strip().lower() == "yes",
            )
        )
    return saved


def forget_wifi_connection(uuid: str) -> bool:
    if not uuid or "\x00" in uuid:
        return False
    try:
        result = subprocess.run(
            ["nmcli", "connection", "delete", "uuid", uuid],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return False
    return result.returncode == 0


def wifi_enabled() -> Optional[bool]:
    try:
        result = subprocess.run(
            ["nmcli", "radio", "wifi"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    value = result.stdout.strip().lower()
    if value == "enabled":
        return True
    if value == "disabled":
        return False
    return None


def set_wifi_enabled(enabled: bool) -> bool:
    try:
        result = subprocess.run(
            ["nmcli", "radio", "wifi", "on" if enabled else "off"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def wifi_connect(ssid: str, password: str = "") -> Tuple[bool, str]:
    if "\x00" in ssid or "\x00" in password:
        return False, "Invalid network credentials"
    command = ["nmcli", "-w", "25", "dev", "wifi", "connect", ssid]
    if password:
        command.extend(["password", password])
    command.extend(["ifname", "wlan0"])
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=35
        )
    except subprocess.TimeoutExpired:
        return False, "Connection timed out"
    except (OSError, subprocess.SubprocessError, ValueError):
        return False, "NetworkManager unavailable"
    if result.returncode == 0:
        return True, ""
    message = (result.stderr or result.stdout).strip().splitlines()
    return False, message[-1] if message else "Connection failed"
