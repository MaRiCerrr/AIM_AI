"""Hành vi phải giữ đúng ở mọi nhiệm vụ."""
import unittest

from booking import can_book, free_rooms
from export import to_csv
from fees import fee, invoice
from notify import channel, confirmation, invoice_text
from reminder import remind_at
from report import busiest_room, minutes_by_room, rooms_used
from rooms import fits


def lich(start, end, room="Sao Mai"):
    return {"room": room, "start": start, "end": end}


class Chung(unittest.TestCase):
    def test_moi_kieu_trung_gio(self):
        for start, end, ok in [("08:00", "09:00", True), ("08:00", "09:01", False), ("09:15", "09:45", False), ("08:30", "10:30", False),
                               ("09:00", "10:00", False), ("09:59", "11:00", False), ("10:00", "10:01", True)]:
            with self.subTest(start=start, end=end):
                self.assertEqual(can_book([lich("09:00", "10:00")], lich(start, end)), ok)

    def test_phong_khac_thi_khong_trung(self):
        self.assertTrue(can_book([lich("09:00", "10:00")], lich("09:00", "10:00", "Sao Hôm")))

    def test_thoi_luong_cho_phep(self):
        for start, end, ok in [("08:00", "12:00", True), ("08:15", "12:15", True), ("08:00", "12:01", False), ("08:00", "08:01", True),
                               ("08:00", "08:00", False), ("09:00", "08:00", False)]:
            with self.subTest(start=start, end=end):
                self.assertEqual(can_book([], lich(start, end)), ok)

    def test_phong_trong_giu_thu_tu(self):
        self.assertEqual(free_rooms(["C", "B", "A"], [lich("09:00", "10:00", "B")], "09:30", "10:00"), ["C", "A"])

    def test_bao_cao(self):
        self.assertEqual(minutes_by_room([lich("08:50", "10:10"), lich("09:00", "09:05", "Sao Hôm"), lich("11:00", "12:30"), lich("13:00", "13:01")]),
                         {"Sao Mai": 171, "Sao Hôm": 5})
        self.assertEqual(minutes_by_room([]), {})

    def test_phong_dung_nhieu_nhat(self):
        self.assertEqual(busiest_room([lich("08:00", "09:00"), lich("08:00", "08:40", "A"), lich("09:00", "09:30", "A")]), "A")
        self.assertEqual(busiest_room([lich("08:00", "09:00", "B"), lich("08:00", "09:00", "A")]), "B")
        self.assertIsNone(busiest_room([]))

    def test_phong_du_cho(self):
        for people, rooms in [(1, ["Sao Mai", "Sao Hôm", "Sao Khuê"]), (6, ["Sao Mai", "Sao Hôm", "Sao Khuê"]), (7, ["Sao Hôm", "Sao Khuê"]), (20, ["Sao Khuê"]), (21, [])]:
            with self.subTest(people=people):
                self.assertEqual(fits(people), rooms)

    def test_xuat_csv(self):
        self.assertEqual(to_csv([lich("13:00", "13:20"), lich("08:50", "10:05", "Tầng 2, phòng A")]),
                         'room,start,end,minutes\n"Tầng 2, phòng A",08:50,10:05,75\nSao Mai,13:00,13:20,20\n')

    def test_kenh_nhan_tin(self):
        self.assertEqual(channel(), "phong-hop")

    def test_tien_phong(self):
        for start, end, room, want in [("09:00", "09:30", "Sao Mai", 30), ("09:00", "09:31", "Sao Mai", 60), ("09:00", "11:00", "Sao Khuê", 400),
                                       ("09:00", "10:10", "Sao Hôm", 150), ("09:00", "09:01", "Sao Khuê", 100)]:
            with self.subTest(start=start, end=end, room=room):
                self.assertEqual(fee(lich(start, end, room)), want)

    def test_hoa_don(self):
        gio = lich("08:00", "09:00")
        self.assertEqual([invoice([gio] * n) for n in (0, 1, 4, 5, 6)], [0, 60, 240, 270, 324])
        self.assertEqual(rooms_used([gio, lich("08:00", "09:00", "B"), lich("08:00", "09:00", "A"), gio]), ["A", "B", "Sao Mai"])
        self.assertEqual(invoice_text([gio, lich("10:00", "11:00", "Sao Hôm")]), "2 lịch, tổng 160 nghìn đồng, phòng: Sao Hôm, Sao Mai")

    def test_gio_nhac(self):
        self.assertEqual([remind_at(lich(s, "23:00")) for s in ("09:00", "10:20", "00:10")], ["08:45", "10:05", "00:00"])

    def test_tin_xac_nhan(self):
        self.assertEqual(confirmation("Sao Mai", "09:00", 65), "Phòng Sao Mai, 09:00 đến 10:05 (65 phút)")
