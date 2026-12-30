import asyncio
import unittest
from unittest.mock import patch

from crazycapy_sv08max_panel.moonraker.client import (
    MoonrakerClient,
    discover_devices,
)
from crazycapy_sv08max_panel.moonraker.state import PrinterState


class MoonrakerClientTests(unittest.IsolatedAsyncioTestCase):
    def test_discover_fans_and_light_types(self):
        fans, lights = discover_devices(
            {
                "fan",
                "fan_generic Chamber1",
                "heater_fan hotend_fan",
                "controller_fan Bed",
                "led Printer_Lights",
                "neopixel Case_Lights",
                "dotstar Strip",
                "output_pin Unrelated",
            }
        )
        self.assertEqual(fans, ["fan", "fan_generic Chamber1"])
        self.assertEqual(
            lights,
            ["dotstar Strip", "led Printer_Lights", "neopixel Case_Lights"],
        )

    async def test_initial_connect_failure_does_not_show_warning(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        with patch(
            "crazycapy_sv08max_panel.moonraker.client.websockets.connect",
            side_effect=OSError("refused"),
        ):
            task = asyncio.create_task(client.run())
            await asyncio.sleep(0.01)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.assertIsNone(state.messages.current)

    async def test_disconnect_after_connection_shows_warning(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        client._has_connected = True
        with patch(
            "crazycapy_sv08max_panel.moonraker.client.websockets.connect",
            side_effect=OSError("refused"),
        ):
            task = asyncio.create_task(client.run())
            await asyncio.sleep(0.01)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.assertIsNotNone(state.messages.current)
        self.assertIn("Moonraker connection lost", state.messages.current.text)

    async def test_fetch_mainsail_printer_name(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        calls = []

        async def request(method, params=None, timeout=10.0):
            calls.append((method, params))
            return {
                "result": {
                    "namespace": "mainsail",
                    "key": "general",
                    "value": {"printername": "TestPrinter"},
                }
            }

        client._request = request  # type: ignore[method-assign]
        await client._fetch_printer_name()
        self.assertEqual(
            calls,
            [
                (
                    "server.database.get_item",
                    {"namespace": "mainsail", "key": "general"},
                )
            ],
        )
        self.assertEqual(state.printer_name, "TestPrinter")
        self.assertEqual(state.display_name, "TestPrinter")


    async def test_resonance_tester_detected_from_gcode_help(self):
        for commands, expected in (
            ({"SHAPER_CALIBRATE": "Calibrate shaper"}, True),
            ({"G28": "Home"}, False),
        ):
            state = PrinterState()
            client = MoonrakerClient("ws://localhost:7125/websocket", state)

            async def request(method, params=None, timeout=10.0, _commands=commands):
                if method == "printer.objects.list":
                    return {"result": {"objects": ["extruder", "heater_bed"]}}
                if method == "printer.gcode.help":
                    return {"result": _commands}
                if method == "printer.objects.subscribe":
                    return {"result": {"status": {}}}
                return {"result": {}}

            async def noop(*args, **kwargs):
                return None

            client._request = request  # type: ignore[method-assign]
            client._fetch_metadata = noop  # type: ignore[method-assign]
            client._fetch_versions = noop  # type: ignore[method-assign]
            await client._subscribe(None)
            self.assertEqual(state.has_resonance_tester, expected)

    async def test_klippy_ready_resubscribes_active_connection(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        calls = []
        subscribed = asyncio.Event()

        async def subscribe(_ws):
            calls.append(True)
            subscribed.set()

        class FakeWebSocket:
            def __init__(self):
                self.sent = False

            def __aiter__(self):
                return self

            async def __anext__(self):
                if self.sent:
                    raise StopAsyncIteration
                self.sent = True
                return '{"method": "notify_klippy_ready", "params": []}'

        client._subscribe = subscribe  # type: ignore[method-assign]
        client._subscribed = True
        await client._receive(FakeWebSocket())
        await asyncio.wait_for(subscribed.wait(), 1.0)
        task = client._resubscribe_task
        if task is not None:
            await task
        self.assertEqual(calls, [True])
        self.assertEqual(state.klippy_state, "ready")

    async def test_resubscribe_retries_transient_failure(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        calls = []

        async def subscribe(_ws):
            calls.append(True)
            if len(calls) == 1:
                raise RuntimeError("busy")

        client._subscribe = subscribe  # type: ignore[method-assign]
        client._subscribed = True
        with patch(
            "crazycapy_sv08max_panel.moonraker.client.RESUBSCRIBE_RETRY_DELAY",
            0.0,
        ):
            client._schedule_resubscribe()
            task = client._resubscribe_task
            assert task is not None
            await task
        self.assertEqual(len(calls), 2)

    async def test_gcode_response_reports_error_message(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)

        async def request(method, params=None, timeout=10.0):
            return {
                "error": {
                    "code": 400,
                    "message": "Extrude below minimum temp",
                }
            }

        client._request = request  # type: ignore[method-assign]
        ok, error = await client.gcode_response("CANCEL_PRINT", timeout=75.0)
        self.assertFalse(ok)
        self.assertIn("Extrude below minimum temp", error)

    async def test_delete_gcode_file_uses_websocket_rpc(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        calls = []

        async def request(method, params=None, timeout=10.0):
            calls.append((method, params))
            return {"result": {"path": "demo.gcode"}}

        client._request = request  # type: ignore[method-assign]
        await client.delete_gcode_file("demo.gcode")
        self.assertEqual(
            calls,
            [("server.files.delete_file", {"path": "gcodes/demo.gcode"})],
        )
        with self.assertRaises(ValueError):
            await client.delete_gcode_file("../config/printer.cfg")

        async def request_error(method, params=None, timeout=10.0):
            return {"error": {"code": 403, "message": "File currently in use"}}

        client._request = request_error  # type: ignore[method-assign]
        with self.assertRaises(RuntimeError) as caught:
            await client.delete_gcode_file("demo.gcode")
        self.assertIn("File currently in use", str(caught.exception))

    async def test_scan_file_metadata_uses_websocket_rpc(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        calls = []

        async def request(method, params=None, timeout=10.0):
            calls.append((method, params))
            return {
                "result": {
                    "estimated_time": 90,
                    "thumbnails": [{"width": 64}],
                }
            }

        client._request = request  # type: ignore[method-assign]
        result = await client.scan_file_metadata("sda1/usb.gcode")
        self.assertEqual(
            calls,
            [
                (
                    "server.files.metascan",
                    {"filename": "sda1/usb.gcode"},
                )
            ],
        )
        self.assertEqual(result["estimated_time"], 90)

        async def request_error(method, params=None, timeout=10.0):
            return {"error": {"code": 404, "message": "File does not exist"}}

        client._request = request_error  # type: ignore[method-assign]
        with self.assertRaises(RuntimeError) as caught:
            await client.scan_file_metadata("sda1/gone.gcode")
        self.assertIn("File does not exist", str(caught.exception))

    async def test_copy_gcode_file_uses_websocket_rpc(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        calls = []

        async def request(method, params=None, timeout=10.0):
            calls.append((method, params))
            return {"result": {"action": "create_file"}}

        client._request = request  # type: ignore[method-assign]
        await client.copy_gcode_file("sda1/usb.gcode", "usb.gcode")
        self.assertEqual(
            calls,
            [
                (
                    "server.files.copy",
                    {
                        "source": "gcodes/sda1/usb.gcode",
                        "dest": "gcodes/usb.gcode",
                    },
                )
            ],
        )
        for bad in ("", "../x.gcode", "a/../b.gcode"):
            with self.assertRaises(ValueError):
                await client.copy_gcode_file(bad, "x.gcode")
            with self.assertRaises(ValueError):
                await client.copy_gcode_file("sda1/x.gcode", bad)

        async def request_error(method, params=None, timeout=10.0):
            return {"error": {"code": 403, "message": "File currently in use"}}

        client._request = request_error  # type: ignore[method-assign]
        with self.assertRaises(RuntimeError) as caught:
            await client.copy_gcode_file("sda1/usb.gcode", "usb.gcode")
        self.assertIn("File currently in use", str(caught.exception))

    async def test_fetch_disk_usage(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)
        paths = []

        async def http_json(path, params=None, timeout=10.0):
            paths.append((path, params))
            return {
                "result": {
                    "disk_usage": {
                        "free": 123,
                        "total": 456,
                        "used": 333,
                    }
                }
            }

        client._http_json = http_json  # type: ignore[method-assign]
        self.assertEqual(
            await client.fetch_disk_usage(), {"free": 123, "total": 456, "used": 333}
        )
        self.assertEqual(
            paths,
            [("/server/files/directory", {"path": "gcodes"})],
        )

    async def test_gcode_response_reports_timeout(self):
        state = PrinterState()
        client = MoonrakerClient("ws://localhost:7125/websocket", state)

        async def request(method, params=None, timeout=10.0):
            raise asyncio.TimeoutError

        client._request = request  # type: ignore[method-assign]
        ok, error = await client.gcode_response("CANCEL_PRINT", timeout=600.0)
        self.assertFalse(ok)
        self.assertEqual(error, "timeout")

if __name__ == "__main__":
    unittest.main()
