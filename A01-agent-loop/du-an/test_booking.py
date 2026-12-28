import unittest

from booking import can_book, free_rooms
from times import duration

BOOKED = [{"room": "Sao Mai", "start": "09:00", "end": "10:00"}]


class BookingTest(unittest.TestCase):
    def test_trung_gio_thi_khong_dat_duoc(self):
        self.assertFalse(can_book(BOOKED, {"room": "Sao Mai", "start": "09:30", "end": "10:30"}))

    def test_hop_noi_tiep_thi_dat_duoc(self):
        self.assertTrue(can_book(BOOKED, {"room": "Sao Mai", "start": "10:00", "end": "11:00"}))

    def test_tim_phong_trong(self):
        self.assertEqual(free_rooms(["Sao Mai", "Sao Hôm"], BOOKED, "09:30", "10:30"), ["Sao Hôm"])

    def test_thoi_luong_qua_gio(self):
        self.assertEqual(duration("09:50", "10:10"), 20)

    def test_dat_dung_bon_tieng(self):
        self.assertTrue(can_book([], {"room": "Sao Mai", "start": "08:30", "end": "12:30"}))

    def test_qua_bon_tieng_thi_khong_dat_duoc(self):
        self.assertFalse(can_book([], {"room": "Sao Mai", "start": "08:30", "end": "12:31"}))


if __name__ == "__main__":
    unittest.main()
