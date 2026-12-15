import unittest

from crazycapy_sv08max_panel.messages import INFO, WARNING, Message
from crazycapy_sv08max_panel.prompt import Prompt, PromptButton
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


if __name__ == "__main__":
    unittest.main()
