import unittest

from crazycapy_sv08max_panel.messages import ERROR, INFO, WARNING, MessageCenter


class MessageCenterTests(unittest.TestCase):
    def test_info_expires(self):
        center = MessageCenter()
        self.assertTrue(center.info("Heating", now=10.0, timeout=2.0))
        self.assertEqual(center.current.severity, INFO)
        self.assertFalse(center.tick(11.0))
        self.assertTrue(center.tick(12.0))
        self.assertIsNone(center.current)

    def test_duplicate_info_refreshes_timer(self):
        center = MessageCenter()
        center.info("Heating", now=10.0, timeout=2.0)
        revision = center.revision
        self.assertFalse(center.info("Heating", now=11.0, timeout=2.0))
        self.assertEqual(center.revision, revision)
        self.assertFalse(center.tick(12.5))
        self.assertTrue(center.tick(13.1))

    def test_info_default_and_long_timeouts(self):
        center = MessageCenter()
        center.info("Heating", now=10.0)
        self.assertEqual(center.current.expires_at, 16.0)
        long_center = MessageCenter()
        long_center.info("word " * 30, now=10.0)
        self.assertEqual(long_center.current.expires_at, 20.0)

    def test_info_does_not_hide_warning(self):
        center = MessageCenter()
        center.warning("Bed is cold", "Print")
        self.assertTrue(center.info("Heating", "Klipper"))
        self.assertEqual(center.current.severity, WARNING)

    def test_error_cannot_be_replaced_by_warning(self):
        center = MessageCenter()
        center.error("Thermal runaway", "Klipper")
        self.assertFalse(center.warning("Check heater", "Klipper"))
        self.assertEqual(center.current.severity, ERROR)

    def test_connect_clears_disconnect(self):
        center = MessageCenter()
        center.warning("Moonraker lost connection", "Moonraker")
        center.error("Thermal runaway", "Klipper")
        self.assertTrue(center.clear_source("Moonraker"))
        self.assertEqual(center.current.severity, ERROR)
        center.dismiss()
        self.assertIsNone(center.current)

    def test_ignored_errors_are_dropped(self):
        center = MessageCenter(ignored_errors=["known"])
        self.assertFalse(center.error("Known issue"))
        self.assertIsNone(center.current)
        center = MessageCenter(ignored_errors=["Unknown command: LOG_Z"])
        self.assertFalse(center.error('Unknown command:"LOG_Z"'))
        self.assertFalse(center.info('Unknown command:"LOG_Z"'))
        self.assertFalse(center.warning('Unknown command:"LOG_Z"'))
        self.assertIsNone(center.current)
        center = MessageCenter()
        center.configure(["Unknown command: LOG_Z"], 0)
        self.assertFalse(center.error('Unknown command:"LOG_Z"'))

    def test_transient_errors_auto_dismiss(self):
        center = MessageCenter(error_auto_dismiss_sec=5)
        center.error("Probe failed", now=10.0)
        self.assertEqual(center.current.severity, ERROR)
        self.assertFalse(center.tick(14.0))
        self.assertTrue(center.tick(15.0))
        self.assertIsNone(center.current)

    def test_warning_can_timeout(self):
        center = MessageCenter()
        center.warning("Buffer unavailable", timeout=5.0, now=10.0)
        self.assertFalse(center.tick(14.0))
        self.assertTrue(center.tick(15.0))
        self.assertIsNone(center.current)

    def test_sticky_errors_do_not_auto_dismiss(self):
        center = MessageCenter(error_auto_dismiss_sec=5)
        center.error("Klipper shutdown", now=10.0, sticky=True)
        self.assertFalse(center.tick(100.0))
        self.assertEqual(center.current.severity, ERROR)

    def test_dismiss_and_clear_source(self):
        center = MessageCenter()
        center.warning("Check bed", "Print")
        self.assertFalse(center.clear_source("Klipper"))
        self.assertTrue(center.clear_source("Print"))
        self.assertIsNone(center.current)
        self.assertFalse(center.dismiss())


if __name__ == "__main__":
    unittest.main()
