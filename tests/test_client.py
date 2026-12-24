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
