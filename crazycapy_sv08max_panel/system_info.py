"""Small host-network helpers for the Wi-Fi page."""

from __future__ import annotations

import ipaddress
import socket
import subprocess
from pathlib import Path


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
