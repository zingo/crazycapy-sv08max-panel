import unittest

from crazycapy_sv08max_panel.formatting import (
    format_duration,
    format_duration_compact,
    format_filament,
    format_remaining,
    is_layer_message,
)


class FormattingTests(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(75), "1m 15s")
        self.assertEqual(format_duration(3720), "1h 02m")

    def test_compact_duration(self):
        self.assertEqual(format_duration_compact(45), "45s")
        self.assertEqual(format_duration_compact(125), "2m")
        self.assertEqual(format_duration_compact(3720), "1h02m")

    def test_remaining(self):
        self.assertEqual(format_remaining(100.0, 40.0), "1m 00s")
        self.assertEqual(format_remaining(10.0, 20.0), "0s")

    def test_layer_message(self):
        self.assertTrue(is_layer_message("Layer 3/298 : Elegoo PLA"))
        self.assertTrue(is_layer_message(" layer 1/2"))
        self.assertFalse(is_layer_message("BED_CHECKER: layer change"))

    def test_filament(self):
        self.assertEqual(format_filament(500), "500 mm")
        self.assertEqual(format_filament(1500), "1.5 m")




if __name__ == "__main__":
    unittest.main()
