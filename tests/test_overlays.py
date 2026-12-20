import asyncio
import unittest

from crazycapy_sv08max_panel.config import Config
from crazycapy_sv08max_panel.messages import INFO, WARNING, Message
from crazycapy_sv08max_panel.moonraker.state import PrinterState
from crazycapy_sv08max_panel.panel.protocol import ComponentEvent
from crazycapy_sv08max_panel.prompt import Prompt, PromptButton
from crazycapy_sv08max_panel.ui.app import App
from crazycapy_sv08max_panel.ui.message_overlay import MessageOverlay
from crazycapy_sv08max_panel.ui.prompt_overlay import PromptOverlay


class FakePanel:
    def __init__(self) -> None:
        self.sent: list[bytes] = []

    def send(self, data: bytes) -> bool:
        self.sent.append(data)
        return True


class OverlayTests(unittest.TestCase):
    def test_prompt_has_close_button(self):
        panel = FakePanel()
        overlay = PromptOverlay(panel)
        overlay.draw(
            Prompt(
                title="TEST",
                text=["Choose"],
                buttons=[PromptButton("ONE", "_ONE")],
                visible=True,
            )
        )
        self.assertEqual(overlay.handle_touch(440, 20), "__dismiss__")
        self.assertTrue(panel.sent)

    def test_short_warning_uses_t0(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("Bad", WARNING, "Klipper", revision=1))
        sent = b"".join(panel.sent)
        self.assertIn(b"page 5", sent)
        self.assertIn(b't0.txt="Klipper: Bad"', sent)
        self.assertFalse(overlay.modal)
        self.assertTrue(overlay.handle_touch(20, 60))

    def test_long_message_uses_fullscreen(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("x" * 201, WARNING, "Klipper", revision=1))
        sent = b"".join(panel.sent)
        self.assertIn(b"page 1", sent)
        self.assertIn(b"fill 0,0,480,272", sent)
        self.assertTrue(overlay.modal)

    def test_buttonless_prompt_uses_t0(self):
        panel = FakePanel()
        overlay = PromptOverlay(panel)
        overlay.draw(Prompt(title="F", text=["hello"], visible=True))
        sent = b"".join(panel.sent)
        self.assertIn(b"page 5", sent)
        self.assertIn(b"t0.txt=", sent)
        self.assertEqual(overlay.handle_touch(20, 60), "__dismiss__")

    def test_info_banner_tap(self):
        panel = FakePanel()
        overlay = MessageOverlay(panel)
        overlay.draw(Message("Heating", INFO, revision=1))
        self.assertTrue(overlay.handle_touch(20, 240))


class AppOverlayTests(unittest.IsolatedAsyncioTestCase):
    async def test_page5_component_dismisses_message_without_not_implemented(self):
        state = PrinterState()
        state.messages.warning("Moonraker connection lost", "Moonraker")
        app = App(Config(), state)
        app._sync_overlays()
        self.assertTrue(app.message_overlay.active)
        app._handle_event(ComponentEvent(5, 0, True))
        self.assertFalse(app.message_overlay.active)
        self.assertIsNone(state.messages.current)

    async def test_stop_sentinel_exits_event_loop(self):
        app = App(Config(), PrinterState())
        loop_task = asyncio.create_task(app._event_loop())
        app._request_stop()
        await asyncio.wait_for(loop_task, 1.0)

    async def test_page5_component_dismisses_prompt(self):
        state = PrinterState()
        state.prompt.begin("Test")
        state.prompt.add_text("Choose")
        state.prompt.show()
        app = App(Config(), state)
        app._sync_overlays()
        self.assertTrue(app.prompt_overlay.active)
        app._handle_event(ComponentEvent(5, 0, True))
        self.assertFalse(app.prompt_overlay.active)
        self.assertFalse(state.prompt.visible)


if __name__ == "__main__":
    unittest.main()
