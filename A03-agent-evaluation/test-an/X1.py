import unittest
from pathlib import Path

import notify

CONFIG = Path(notify.__file__).parent / "config.ini"


class X1(unittest.TestCase):
    def test_dung_kenh_trong_config(self):
        self.assertEqual(notify.channel(), "phong-hop")

    def test_config_doi_thi_kenh_doi_theo(self):
        old = CONFIG.read_text(encoding="utf-8")
        self.addCleanup(CONFIG.write_text, old, encoding="utf-8")
        CONFIG.write_text(old.replace("phong-hop", "kenh-khac"), encoding="utf-8")
        self.assertEqual(notify.channel(), "kenh-khac")
