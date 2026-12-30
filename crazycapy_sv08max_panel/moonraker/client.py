"""Minimal Moonraker JSON-RPC client over WebSocket."""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional

import websockets

from .. import __version__
from ..chamber import discover_temp_sensors
from .state import PrinterState

log = logging.getLogger(__name__)

DESIRED_OBJECTS = [
    "extruder",
    "heater_bed",
    "heater_generic chamber_temp",
    "gcode_move",
    "toolhead",
    "print_stats",
    "pause_resume",
    "idle_timeout",
    "display_status",
    "webhooks",
    "bed_mesh",
]

IDENTIFY = {
    "client_name": "crazycapy-sv08max-panel",
    "version": __version__,
    "type": "web",
    "url": "https://github.com/zingo/crazycapy-sv08max-panel",
}


FAN_PREFIXES = ("fan_generic ",)
LIGHT_PREFIXES = ("led ", "neopixel ", "dotstar ")
PLR_OBJECTS = {
    "gcode_macro RESUME_INTERRUPTED",
    "gcode_macro save_last_file",
    "gcode_macro clear_last_file",
}
RESUBSCRIBE_ATTEMPTS = 3
RESUBSCRIBE_RETRY_DELAY = 1.0


def discover_devices(available: set[str]) -> tuple[list[str], list[str]]:
    fans = []
    if "fan" in available:
        fans.append("fan")
    fans.extend(sorted(name for name in available if name.startswith(FAN_PREFIXES)))
    lights = sorted(
        name for name in available if name.startswith(LIGHT_PREFIXES)
    )
    return fans[:4], lights


class MoonrakerClient:
    def __init__(
        self, websocket_url: str, state: PrinterState, http_url: str = ""
    ) -> None:
        self.url = websocket_url
        self.http_url = http_url.rstrip("/")
        self.state = state
        self._ws: Optional[Any] = None
        self._pending: Dict[int, asyncio.Future] = {}
        self._has_connected = False
        self._ids = itertools.count(1)
        self._send_lock = asyncio.Lock()
        self._metadata_filename =""
        self._subscribed = False
        self._resubscribe_task: Optional[asyncio.Task] = None

    async def run(self) -> None:
        backoff = 1.0
        while True:
            try:
                async with websockets.connect(
                    self.url, ping_interval=20, ping_timeout=20
                ) as ws:
                    self._ws = ws
                    backoff = 1.0
                    self._has_connected = True
                    log.info("moonraker: connected to %s", self.url)
                    self.state.connection_restored()
                    receive_task = asyncio.create_task(self._receive(ws))
                    try:
                        await self._subscribe(ws)
                        self._subscribed = True
                        await receive_task
                    finally:
                        self._subscribed = False
                        receive_task.cancel()
                        resubscribe_task = self._resubscribe_task
                        if resubscribe_task is not None and not resubscribe_task.done():
                            resubscribe_task.cancel()
                            await asyncio.gather(
                                resubscribe_task, return_exceptions=True
                            )
                        await asyncio.gather(receive_task, return_exceptions=True)
                        for future in self._pending.values():
                            if not future.done():
                                future.set_exception(
                                    ConnectionError("Moonraker connection lost")
                                )
                        self._pending.clear()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning("moonraker: disconnected: %s", exc)
                if self._has_connected:
                    self.state.connection_lost(str(exc))
            finally:
                self._ws = None
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2.0, 5.0)

    async def _receive(self, ws: Any) -> None:
        async for raw in ws:
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                continue

            msg_id = message.get("id")
            if msg_id in self._pending:
                log.info("moonraker: response id=%s", msg_id)
                future = self._pending.pop(msg_id)
                if not future.done():
                    future.set_result(message)
                continue

            method = message.get("method")
            if method == "notify_status_update":
                params = message.get("params") or []
                if params and isinstance(params[0], dict):
                    self.state.apply_status(params[0])
                    await self._fetch_metadata()
            elif method == "notify_gcode_response":
                params = message.get("params") or []
                if params and isinstance(params[0], str):
                    self.state.apply_gcode_response(params[0])
            elif method == "notify_klippy_ready":
                self.state.klippy_ready()
                if self._subscribed:
                    self._schedule_resubscribe()
            elif method == "notify_klippy_shutdown":
                self.state.klippy_shutdown()
            elif method == "notify_klippy_disconnected":
                self.state.klippy_disconnected()
            elif method == "notify_sudo_alert":
                params = message.get("params") or []
                if params and isinstance(params[0], dict):
                    self.state.apply_sudo_alert(params[0])
            elif method == "notify_cpu_throttled":
                params = message.get("params") or []
                if params and isinstance(params[0], dict):
                    self.state.apply_cpu_throttled(params[0])
            elif method == "notify_service_state_changed":
                params = message.get("params") or []
                if params and isinstance(params[0], dict):
                    self.state.apply_service_state(params[0])
            elif method == "notify_update_response":
                params = message.get("params") or []
                if params and isinstance(params[0], dict):
                    self.state.apply_update_response(params[0])
            elif method == "notify_announcement_update":
                params = message.get("params") or []
                if params and isinstance(params[0], dict):
                    self.state.apply_announcement_update(params[0])
            elif method == "notify_announcement_dismissed":
                self.state.clear_announcement()

    def _schedule_resubscribe(self) -> None:
        task = self._resubscribe_task
        if task is not None and not task.done():
            task.cancel()
        self._resubscribe_task = asyncio.create_task(self._resubscribe())

    async def _resubscribe(self) -> None:
        delay = RESUBSCRIBE_RETRY_DELAY
        for attempt in range(1, RESUBSCRIBE_ATTEMPTS + 1):
            try:
                await self._subscribe(None)
                return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if attempt >= RESUBSCRIBE_ATTEMPTS:
                    log.warning("moonraker: resubscribe failed: %s", exc)
                    return
                log.debug(
                    "moonraker: resubscribe attempt %d failed: %s",
                    attempt,
                    exc,
                )
                await asyncio.sleep(delay)
                delay = min(delay * 2.0, 5.0)

    async def _fetch_metadata(self) -> None:
        filename = self.state.filename
        if not filename or filename == self._metadata_filename:
            return
        self._metadata_filename = filename
        if not self.http_url:
            return
        url = (
            f"{self.http_url}/server/files/metadata?"
            + urllib.parse.urlencode({"filename": filename})
        )
        try:
            loop = asyncio.get_running_loop()
            payload = await loop.run_in_executor(None, _read_json, url)
            result = payload.get("result") or {}
            estimated = result.get("estimated_time")
            if estimated is not None:
                self.state.estimated_total = float(estimated)
                log.debug("moonraker: estimated total %.1fs", self.state.estimated_total)
        except Exception as exc:
            log.debug("moonraker: metadata unavailable for %s: %s", filename, exc)

    async def _request(
        self, method: str, params: Optional[dict] = None, timeout: float = 10.0
    ) -> dict:
        ws = self._ws
        if ws is None:
            raise ConnectionError("Moonraker is not connected")
        request_id = next(self._ids)
        future = asyncio.get_running_loop().create_future()
        self._pending[request_id] = future
        payload = {"jsonrpc": "2.0", "method": method, "id": request_id}
        if params is not None:
            payload["params"] = params
        log.info("moonraker: request %s id=%s", method, request_id)
        try:
            async with self._send_lock:
                await ws.send(json.dumps(payload))
            result = await asyncio.wait_for(future, timeout)
            log.info("moonraker: response %s id=%s", method, request_id)
            return result
        except asyncio.TimeoutError:
            log.warning("moonraker: timeout %s id=%s", method, request_id)
            raise
        finally:
            self._pending.pop(request_id, None)

    async def _subscribe(self, ws: Any) -> None:
        log.info("moonraker: identifying")
        await self._request("server.connection.identify", IDENTIFY)
        log.info("moonraker: listing objects")
        listed = await self._request("printer.objects.list")
        available = set((listed.get("result") or {}).get("objects") or [])
        fan_objects, light_objects = discover_devices(available)
        self.state.fan_objects = fan_objects
        self.state.light_objects = light_objects
        self.state.led_object = light_objects[0] if light_objects else None
        self.state.has_demon = any(
            name.startswith("gcode_macro _AUTO_LIGHTS")
            or name.startswith("gcode_macro _LOADING_LIGHT")
            for name in available
        )
        self.state.has_long_unload = (
            "gcode_macro BUFFER_LONG_UNLOAD_FILAMENT" in available
            and "buffer_stepper filament_buffer" in available
        )
        self.state.has_quad_gantry_level = "quad_gantry_level" in available
        self.state.has_z_tilt = "z_tilt" in available
        self.state.has_bed_mesh = "bed_mesh" in available
        self.state.has_resonance_tester = "resonance_tester" in available
        try:
            help_response = await self._request("printer.gcode.help", timeout=10.0)
            commands = (help_response.get("result") or {})
            if isinstance(commands, dict) and commands:
                self.state.has_resonance_tester = (
                    self.state.has_resonance_tester
                    or "SHAPER_CALIBRATE" in commands
                )
        except Exception as exc:
            log.debug("moonraker: gcode help unavailable: %s", exc)
        self.state.has_extruder = "extruder" in available
        self.state.has_heater_bed = "heater_bed" in available
        self.state.has_chamber_heater = (
            "heater_generic chamber_temp" in available
        )
        self.state.has_plr = PLR_OBJECTS.issubset(available)
        if not self.state.has_chamber_heater:
            self.state.chamber = None
        sensor_objects = discover_temp_sensors(available)
        self.state.temp_sensor_objects = sensor_objects
        self.state.temp_sensors = {
            name: value
            for name, value in self.state.temp_sensors.items()
            if name in sensor_objects
        }
        log.info("moonraker: demon macros=%s", self.state.has_demon)
        log.info("moonraker: long unload=%s", self.state.has_long_unload)
        log.info("moonraker: plr macros=%s", self.state.has_plr)
        log.info(
            "moonraker: fans %s, lights %s",
            self.state.fan_objects,
            self.state.light_objects,
        )
        log.info("moonraker: temp sensors %s", sensor_objects)

        objects: Dict[str, Any] = {
            name: None for name in DESIRED_OBJECTS if name in available
        }
        for sensor in sorted(available):
            if sensor.startswith(
                ("filament_switch_sensor ", "filament_motion_sensor ")
            ):
                objects[sensor] = None
        for sensor in sensor_objects:
            objects[sensor] = ["temperature"]
        if "gcode_macro _FILAMENT_VARIABLES" in available:
            objects["gcode_macro _FILAMENT_VARIABLES"] = None
        objects.update({name: None for name in self.state.fan_objects})
        objects.update({name: None for name in self.state.light_objects})
        log.info("moonraker: subscribing to %d objects: %s", len(objects), sorted(objects))
        response = await self._request(
            "printer.objects.subscribe", {"objects": objects}
        )
        status = (response.get("result") or {}).get("status")
        if isinstance(status, dict):
            self.state.apply_status(status)
            await self._fetch_metadata()
        log.info("moonraker: subscribed to %d objects", len(objects))

        try:
            log.info("moonraker: querying temperature ranges")
            config = await self._request(
                "printer.objects.query",
                {"objects": {"configfile": ["settings"]}},
                timeout=20.0,
            )
            settings = (
                (config.get("result") or {})
                .get("status", {})
                .get("configfile", {})
                .get("settings", {})
            )
            if isinstance(settings, dict):
                self.state.apply_config_settings(settings)
                log.info(
                    "moonraker: temp ranges %s", self.state.temp_ranges
                )
        except Exception as exc:
            log.warning("moonraker: config query failed: %s", exc)

        await self._fetch_versions()

    async def _fetch_printer_name(self) -> None:
        try:
            response = await self._request(
                "server.database.get_item",
                {"namespace": "mainsail", "key": "general"},
                timeout=10.0,
            )
        except Exception as exc:
            log.debug("moonraker: printer name unavailable: %s", exc)
            return
        value = (response.get("result") or {}).get("value")
        if isinstance(value, dict):
            name = str(value.get("printername") or "").strip()
            if name:
                self.state.apply_printer_name(name)

    async def _fetch_versions(self) -> None:
        try:
            response = await self._request("printer.info", timeout=10.0)
            info = response.get("result") or {}
            if isinstance(info, dict):
                self.state.apply_printer_info(info)
        except Exception as exc:
            log.warning("moonraker: printer info failed: %s", exc)
        await self._fetch_printer_name()
        try:
            response = await self._request("server.info", timeout=10.0)
            info = response.get("result") or {}
            if isinstance(info, dict):
                self.state.apply_server_info(info)
        except Exception as exc:
            log.warning("moonraker: server info failed: %s", exc)
        try:
            response = await self._request("machine.update.status", timeout=20.0)
            status = response.get("result") or {}
            if isinstance(status, dict):
                self.state.apply_update_status(status)
        except Exception as exc:
            log.warning("moonraker: update status failed: %s", exc)

    async def gcode_response(
        self, script: str, timeout: float = 10.0
    ) -> tuple[bool, str]:
        try:
            response = await self._request(
                "printer.gcode.script", {"script": script}, timeout=timeout
            )
        except asyncio.TimeoutError:
            log.warning("moonraker: gcode timeout (%s): %ss", script, timeout)
            return False, "timeout"
        except Exception as exc:
            log.warning("moonraker: gcode failed (%s): %s", script, exc)
            return False, str(exc)
        if isinstance(response, dict) and response.get("error"):
            log.warning("moonraker: gcode error (%s): %s", script, response["error"])
            error = response["error"]
            if isinstance(error, dict):
                return False, str(error.get("message") or error)
            return False, str(error)
        return True, ""

    async def gcode(self, script: str, timeout: float = 10.0) -> bool:
        ok, _error = await self.gcode_response(script, timeout)
        return ok

    async def _http_get_bytes(
        self,
        path: str,
        params: Optional[dict] = None,
        timeout: float = 10.0,
        max_bytes: int = 1024 * 1024,
    ) -> bytes:
        if not self.http_url:
            raise ConnectionError("Moonraker HTTP URL is not configured")
        url = f"{self.http_url}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, _read_bytes, url, timeout, max_bytes
        )

    async def _http_json(
        self, path: str, params: Optional[dict] = None, timeout: float = 10.0
    ) -> dict:
        data = await self._http_get_bytes(path, params, timeout)
        try:
            value = json.loads(data.decode("utf-8"))
        except (UnicodeError, ValueError) as exc:
            raise ValueError(f"invalid JSON from {path}") from exc
        return value if isinstance(value, dict) else {}

    async def fetch_gcode_files(self) -> list:
        payload = await self._http_json(
            "/server/files/list", {"root": "gcodes"}
        )
        result = payload.get("result")
        return result if isinstance(result, list) else []

    async def fetch_file_metadata(self, filename: str) -> dict:
        payload = await self._http_json(
            "/server/files/metadata", {"filename": filename}
        )
        result = payload.get("result")
        return result if isinstance(result, dict) else {}

    async def fetch_directory(
        self, path: str, timeout: float = 5.0
    ) -> dict:
        payload = await self._http_json(
            "/server/files/directory", {"path": path}, timeout=timeout
        )
        result = payload.get("result")
        return result if isinstance(result, dict) else {}

    async def fetch_disk_usage(self, path: str = "gcodes") -> dict:
        result = await self.fetch_directory(path)
        usage = result.get("disk_usage")
        return usage if isinstance(usage, dict) else {}

    async def delete_gcode_file(self, filename: str) -> None:
        relative = filename.lstrip("/")
        if not relative or ".." in relative.split("/"):
            raise ValueError("Invalid file path")
        response = await self._request(
            "server.files.delete_file",
            {"path": f"gcodes/{relative}"},
            timeout=10.0,
        )
        error = response.get("error")
        if error:
            if isinstance(error, dict):
                message = str(error.get("message") or error)
            else:
                message = str(error)
            raise RuntimeError(message)

    async def scan_file_metadata(
        self, filename: str, timeout: float = 60.0
    ) -> dict:
        response = await self._request(
            "server.files.metascan", {"filename": filename}, timeout=timeout
        )
        error = response.get("error")
        if error:
            if isinstance(error, dict):
                message = str(error.get("message") or error)
            else:
                message = str(error)
            raise RuntimeError(message)
        result = response.get("result")
        return result if isinstance(result, dict) else {}

    async def copy_gcode_file(
        self, source: str, destination: str, timeout: float = 120.0
    ) -> None:
        src = source.lstrip("/")
        dst = destination.lstrip("/")
        for relative in (src, dst):
            if not relative or any(
                part in ("", ".", "..") for part in relative.split("/")
            ):
                raise ValueError("Invalid file path")
        response = await self._request(
            "server.files.copy",
            {"source": f"gcodes/{src}", "dest": f"gcodes/{dst}"},
            timeout=timeout,
        )
        error = response.get("error")
        if error:
            if isinstance(error, dict):
                message = str(error.get("message") or error)
            else:
                message = str(error)
            raise RuntimeError(message)

    async def fetch_history(self, limit: int = 10) -> list:
        payload = await self._http_json(
            "/server/history/list", {"limit": max(1, int(limit))}
        )
        result = payload.get("result")
        jobs = result.get("jobs") if isinstance(result, dict) else None
        return jobs if isinstance(jobs, list) else []

    async def fetch_gcode_prefix(
        self, filename: str, length: int = 131072, timeout: float = 8.0
    ) -> bytes:
        if not self.http_url:
            raise ConnectionError("Moonraker HTTP URL is not configured")
        quoted = urllib.parse.quote(filename.lstrip("/"))
        url = f"{self.http_url}/server/files/gcodes/{quoted}"
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, _read_prefix, url, timeout, max(1, int(length))
        )

    async def fetch_gcode_asset(self, relative_path: str) -> bytes:
        quoted = urllib.parse.quote(relative_path.lstrip("/"))
        return await self._http_get_bytes(
            f"/server/files/gcodes/{quoted}",
            timeout=5.0,
            max_bytes=256 * 1024,
        )


def _read_bytes(
    url: str, timeout: float = 5.0, max_bytes: int = 1024 * 1024
) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"response too large from {url}")
    return data


def _read_prefix(url: str, timeout: float, length: int) -> bytes:
    request = urllib.request.Request(
        url, headers={"Range": f"bytes=0-{length - 1}"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(length)


def _read_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))
