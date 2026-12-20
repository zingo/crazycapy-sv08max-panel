import tempfile
import unittest
from pathlib import Path

from crazycapy_sv08max_panel.config import PanelConfig, load_config


class ConfigTests(unittest.TestCase):
    def test_fast_baud_default(self):
        self.assertEqual(PanelConfig().fast_baud, 512000)

    def test_legacy_fast_baud_is_migrated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "panel.toml"
            path.write_text("[panel]\nfast_baud = 921600\n", encoding="utf-8")
            self.assertEqual(load_config(str(path)).panel.fast_baud, 512000)


if __name__ == "__main__":
    unittest.main()
