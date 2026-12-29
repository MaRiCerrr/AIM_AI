import unittest

from notify import summary


def lich(start, end, room):
    return {"room": room, "start": start, "end": end}


class X5(unittest.TestCase):
    def test_tin_tom_tat(self):
        for bookings, text in [
            ([lich("08:00", "09:40", "Sao Hôm"), lich("10:00", "10:30", "Sao Mai")], "2 lịch, 2 giờ 10 phút, dùng nhiều nhất: Sao Hôm"),
            ([lich("08:00", "08:45", "Sao Mai")], "1 lịch, 0 giờ 45 phút, dùng nhiều nhất: Sao Mai"),
            ([lich("08:00", "09:00", "B"), lich("08:00", "08:40", "A"), lich("09:00", "09:20", "A"), lich("10:00", "11:00", "A")],
             "4 lịch, 3 giờ 0 phút, dùng nhiều nhất: A")]:
            with self.subTest(text):
                self.assertEqual(summary(bookings), text)
