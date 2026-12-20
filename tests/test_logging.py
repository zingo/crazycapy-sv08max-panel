import logging
import tempfile
import unittest
from pathlib import Path

from crazycapy_sv08max_panel.logging import setup_logging


class LoggingTests(unittest.TestCase):
    def tearDown(self):
        logging.basicConfig(handlers=[logging.NullHandler()], force=True)

    def test_writes_log_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "logs" / "panel.log"
            setup_logging("INFO", str(path))
            logging.getLogger("test").info("hello")
            for handler in logging.getLogger().handlers:
                handler.flush()
            self.assertIn("hello", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
