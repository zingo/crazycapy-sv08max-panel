"""Small host-network helpers for the Wi-Fi page."""

from __future__ import annotations

import ipaddress
import re
import socket
import subprocess
from pathlib import Path
from typing import Tuple


def primary_ipv4() -> str:
    try:
        result = subprocess.run(
            ["hostname", "-I"], capture_output=True, text=True, timeout=2
        )
    except (OSError, subprocess.SubprocessError):
        result = None
    if result is not None:
        for token in result.stdout.split():
            try:
                address = ipaddress.ip_address(token)
            except ValueError:
                continue
            if address.version == 4 and not address.is_loopback:
                return str(address)
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "unknown"


def ethernet_link(name: str = "eth0") -> str:
    try:
        speed = Path(f"/sys/class/net/{name}/speed").read_text().strip()
        duplex = Path(f"/sys/class/net/{name}/duplex").read_text().strip()
    except OSError:
        return ""
    if not speed:
        return ""
    if duplex:
        return f"{speed} Mbps {duplex} duplex"
    return f"{speed} Mbps"


def wifi_signal() -> str:
    try:
        lines = Path("/proc/net/wireless").read_text().splitlines()
    except OSError:
        lines = []
    for line in lines:
        if not line.strip().startswith("wlan0:"):
            continue
        fields = line.split()
        if len(fields) >= 4:
            level = fields[3].rstrip(".")
            if level:
                return f"{level} dBm"
    try:
        result = subprocess.run(
            ["iw", "dev", "wlan0", "link"],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    for line in result.stdout.splitlines():
        if "signal:" in line:
            return line.split("signal:", 1)[1].strip()
    return ""


def interface_ipv4(name: str) -> str:
    try:
        result = subprocess.run(
            ["ip", "-4", "-o", "addr", "show", "dev", name],
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    for token in result.stdout.split():
        if token.startswith("inet"):
            continue
        candidate = token.split("/", 1)[0]
        try:
            address = ipaddress.ip_address(candidate)
        except ValueError:
            continue
        if address.version == 4 and not address.is_loopback:
            return str(address)
    return ""


def interface_mac(name: str = "wlan0") -> str:
    try:
        value = Path(f"/sys/class/net/{name}/address").read_text().strip()
    except OSError:
        return ""
    return value


def wifi_ssid() -> str:
    for command in (
        ["iwgetid", "-r"],
        ["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"],
    ):
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=2
            )
        except (OSError, subprocess.SubprocessError):
            continue
        output = result.stdout.strip()
        if not output:
            continue
        if command[0] == "nmcli":
            for line in output.splitlines():
                if line.startswith("yes:"):
                    return line.split(":", 1)[1]
            continue
        return output
    return "unknown"


def _git_describe(path: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "describe", "--tags", "--always", "--dirty"],
            capture_output=True,
            text=True,
            timeout=1.5,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0:
        return ""
    return result.stdout.strip()


def local_klipper_info(home: Path | None = None) -> Tuple[str, str]:
    base = home or Path.home()
    for name, path in (
        ("Klipper", base / "klipper"),
        ("Kalico", base / "kalico"),
        ("Klipper", Path("/home/sovol/klipper")),
        ("Kalico", Path("/home/sovol/kalico")),
    ):
        if not (path / ".git").exists():
            continue
        version = _git_describe(path)
        if version:
            return name, version
    return "Klipper", ""


def local_demon_info(home: Path | None = None) -> Tuple[bool, str]:
    base = home or Path.home()
    config = base / "printer_data" / "config"
    demon = config / "Demon_Klipper_Essentials_Unified"
    settings = sorted(
        (config / "Demon_User_Files").glob("demon_user_settings_v*.cfg")
    )
    if not demon.exists() and not settings:
        return False, ""
    if (demon / ".git").exists():
        version = _git_describe(demon)
        if version:
            return True, version
    for path in reversed(settings):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        match = re.search(
            r'variable_demon_version:\s*"([^"]+)"', text
        )
        if match:
            return True, match.group(1)
    return True, ""
