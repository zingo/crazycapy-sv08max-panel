import unittest

from crazycapy_sv08max_panel.panel.protocol import (
    TERM,
    ComponentEvent,
    PageEvent,
    SliderEvent,
    TextEvent,
    TouchEvent,
    add,
    alpha,
    font,
    page,
    parse_packets,
    text,
    text_lines,
)


class EncodingTests(unittest.TestCase):
    def test_text(self):
        self.assertEqual(text("t0", "215"), b't0.txt="215"\xff\xff\xff')

    def test_text_escapes(self):
        self.assertEqual(text("t0", 'a"b\\c'), b't0.txt="a\'b/c"\xff\xff\xff')

    def test_text_lines(self):
        self.assertEqual(
            text_lines("t1", ["WLAN: 192.168.0.6", "SSID: MrAndersen5G"]),
            b't1.txt="WLAN: 192.168.0.6\\rSSID: MrAndersen5G"\xff\xff\xff',
        )

    def test_add(self):
        self.assertEqual(add("s0.id", 0, 42), b"add s0.id,0,42\xff\xff\xff")

    def test_alpha(self):
        self.assertEqual(alpha("t4", 127), b"t4.aph=127\xff\xff\xff")

    def test_font(self):
        self.assertEqual(font("t1", 2), b"t1.font=2\xff\xff\xff")

    def test_page(self):
        self.assertEqual(page(10), b"page 10\xff\xff\xff")


class ParserTests(unittest.TestCase):
    def test_component(self):
        events, rest = parse_packets(b"\x65\x0a\x00\x01" + TERM)
        self.assertEqual(events, [ComponentEvent(10, 0, True)])
        self.assertEqual(rest, b"")

    def test_component_release(self):
        events, rest = parse_packets(b"\x65\x0a\x00\x00" + TERM)
        self.assertEqual(events, [ComponentEvent(10, 0, False)])
        self.assertEqual(rest, b"")

    def test_component_without_event_byte(self):
        events, rest = parse_packets(b"\x65\x0a\x04" + TERM)
        self.assertEqual(events, [ComponentEvent(10, 4, True)])
        self.assertEqual(rest, b"")

    def test_page(self):
        events, rest = parse_packets(b"\x66\x0a" + TERM)
        self.assertEqual(events, [PageEvent(10)])
        self.assertEqual(rest, b"")

    def test_touch(self):
        events, rest = parse_packets(b"\x67\x00\xdd\x00\x3f\x01" + TERM)
        self.assertEqual(events, [TouchEvent(221, 63, True)])
        self.assertEqual(rest, b"")

    def test_slider(self):
        events, rest = parse_packets(b"\x71\x0a\x00\x2a\x01" + TERM)
        self.assertEqual(events, [SliderEvent(10, 0, 42, 1)])
        self.assertEqual(events[0].value, 298)
        self.assertEqual(rest, b"")

    def test_text_event(self):
        events, rest = parse_packets(b"\x70hello" + TERM)
        self.assertEqual(events, [TextEvent("hello")])
        self.assertEqual(rest, b"")

    def test_wifi_keyboard_event_skips_header_byte(self):
        events, rest = parse_packets(b"\x70\x00secret\x00" + TERM)
        self.assertEqual(events, [TextEvent("secret")])
        self.assertEqual(rest, b"")

    def test_wifi_keyboard_event_without_terminator(self):
        events, rest = parse_packets(b"\x70\x00hujHamburare")
        self.assertEqual(events, [TextEvent("hujHamburare")])
        self.assertEqual(rest, b"")

    def test_ack_is_ignored(self):
        events, rest = parse_packets(b"\x01" + TERM)
        self.assertEqual(events, [])
        self.assertEqual(rest, b"")

    def test_partial_component_with_event_byte(self):
        packet = b"\x65\x0a\x00\x01" + TERM
        events, rest = parse_packets(packet[:-1])
        self.assertEqual(events, [])
        self.assertEqual(rest, packet[:-1])

        events, rest = parse_packets(rest + packet[-1:])
        self.assertEqual(events, [ComponentEvent(10, 0, True)])
        self.assertEqual(rest, b"")

    def test_partial_packet(self):
        events, rest = parse_packets(b"\x67\x00\xdd")
        self.assertEqual(events, [])
        self.assertEqual(rest, b"\x67\x00\xdd")

        events, rest = parse_packets(rest + b"\x00\x3f\x01" + TERM)
        self.assertEqual(events, [TouchEvent(221, 63, True)])
        self.assertEqual(rest, b"")

    def test_out_of_range_touch_is_still_parsed(self):
        events, _ = parse_packets(b"\x67\xff\xff\x00\x79\x01" + TERM)
        self.assertEqual(events, [TouchEvent(65535, 121, True)])
        self.assertFalse(events[0].valid())


if __name__ == "__main__":
    unittest.main()
