import unittest

from booking import can_book
from reminder import upcoming
from report import minutes_by_room
from schedule import free_slots

BOOKED = [{"room": "Sao Mai", "start": "09:00", "end": "10:00"},
          {"room": "Sao Mai", "start": "13:30", "end": "15:00"},
          {"room": "Sao Hôm", "start": "09:50", "end": "10:10"}]


class BookRoomTest(unittest.TestCase):
    def test_trung_gio_thi_khong_dat_duoc(self):
        self.assertFalse(can_book(BOOKED, {"room": "Sao Mai", "start": "09:30", "end": "10:30"}))

    def test_hop_noi_tiep_thi_dat_duoc(self):
        self.assertTrue(can_book(BOOKED, {"room": "Sao Mai", "start": "10:00", "end": "11:00"}))

    def test_gio_ket_thuc_truoc_gio_bat_dau(self):
        self.assertFalse(can_book([], {"room": "Sao Mai", "start": "11:00", "end": "10:00"}))

    def test_bao_cao_so_phut(self):
        self.assertEqual(minutes_by_room(BOOKED), {"Sao Mai": 150, "Sao Hôm": 20})

    def test_nhac_lich_trong_15_phut(self):
        self.assertEqual([b["start"] for b in upcoming(BOOKED, "08:50")], ["09:00"])
        self.assertEqual(upcoming(BOOKED, "10:00"), [])

    def test_khoang_trong(self):
        self.assertEqual(free_slots(BOOKED, "Sao Mai"), [("08:00", "09:00"), ("10:00", "13:30"), ("15:00", "18:00")])
        self.assertEqual(free_slots(BOOKED, "Sao Hôm", at_least=120), [("10:10", "18:00")])


if __name__ == "__main__":
    unittest.main()
