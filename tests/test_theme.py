import unittest

from crazycapy_sv08max_panel.theme import (
    OFF,
    TARGET_IDLE,
    heat_color,
    pulse_rgb,
    rgb565,
    target_color,
)


class ThemeTests(unittest.TestCase):
    def test_rgb565(self):
        self.assertEqual(rgb565(255, 0, 0), 63488)
        self.assertEqual(rgb565(0, 255, 0), 2016)
        self.assertEqual(rgb565(0, 0, 255), 31)
        self.assertEqual(rgb565(255, 255, 255), 65535)

    def test_heat_scale_endpoints(self):
        self.assertEqual(heat_color(0.0, (0.0, 300.0)), rgb565(0, 80, 255))
        self.assertEqual(heat_color(300.0, (0.0, 300.0)), rgb565(255, 0, 0))
        self.assertEqual(heat_color(100.0, (0.0, 100.0)), rgb565(255, 0, 0))
        self.assertEqual(heat_color(150.0, (0.0, 300.0)), rgb565(255, 110, 0))

    def test_heat_scale_clamps(self):
        self.assertEqual(heat_color(-10.0, (0.0, 100.0)), rgb565(0, 80, 255))
        self.assertEqual(heat_color(500.0, (0.0, 300.0)), rgb565(255, 0, 0))

    def test_target_off_and_idle(self):
        self.assertEqual(target_color(30.0, 0.0), OFF)
        self.assertEqual(target_color(35.0, 35.0), TARGET_IDLE)

    def test_pulse_is_subtle(self):
        base = (255, 110, 0)
        self.assertEqual(pulse_rgb(base, 0.75, 0.07), base)
        bright = pulse_rgb(base, 0.25, 0.07)
        self.assertNotEqual(bright, base)
        self.assertLessEqual(abs(bright[1] - base[1]), 10)
        self.assertLessEqual(abs(bright[2] - base[2]), 10)

    def test_target_heating(self):
        near = target_color(30.0, 35.0)
        far = target_color(20.0, 300.0)
        self.assertNotEqual(near, OFF)
        self.assertNotEqual(near, TARGET_IDLE)
        self.assertNotEqual(far, OFF)
        self.assertNotEqual(far, TARGET_IDLE)


if __name__ == "__main__":
    unittest.main()
