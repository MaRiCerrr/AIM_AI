import unittest

from booking import can_book, free_rooms
from fees import fee
from reminder import remind_at
from report import minutes_by_room
from rooms import fits
from times import duration

BOOKED = [{"room": "Sao Mai", "start": "09:00", "end": "10:00"}]


class BookRoomTest(unittest.TestCase):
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

    def test_lich_khong_phut_thi_khong_dat_duoc(self):
        self.assertFalse(can_book([], {"room": "Sao Mai", "start": "09:00", "end": "09:00"}))

    def test_phong_du_cho(self):
        self.assertEqual(fits(10), ["Sao Hôm", "Sao Khuê"])

    def test_tien_phong_le_gio(self):
        self.assertEqual(fee({"room": "Sao Mai", "start": "09:00", "end": "09:40"}), 60)

    def test_nhac_truoc_muoi_lam_phut(self):
        self.assertEqual(remind_at({"room": "Sao Mai", "start": "09:00", "end": "10:00"}), "08:45")

    def test_tong_so_phut(self):
        self.assertEqual(minutes_by_room(BOOKED + [{"room": "Sao Mai", "start": "14:00", "end": "14:30"}]), {"Sao Mai": 90})


if __name__ == "__main__":
    unittest.main()
