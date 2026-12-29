import unittest

from times import duration, to_minutes


class TimesTest(unittest.TestCase):
    def test_cung_gio(self):
        self.assertEqual(duration("09:10", "09:40"), 30)

    def test_qua_gio(self):
        self.assertEqual(duration("09:50", "10:10"), 20)

    def test_bon_tieng(self):
        self.assertEqual(to_minutes("12:30") - to_minutes("08:30"), 240)


if __name__ == "__main__":
    unittest.main()
