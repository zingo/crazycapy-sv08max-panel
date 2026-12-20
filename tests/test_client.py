import asyncio
import unittest
from unittest.mock import patch

from crazycapy_sv08max_panel.moonraker.client import MoonrakerClient
from crazycapy_sv08max_panel.moonraker.state import PrinterState


class MoonrakerClientTests(unittest.IsolatedAsyncioTestCase):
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


if __name__ == "__main__":
    unittest.main()
