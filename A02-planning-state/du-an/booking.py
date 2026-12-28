"""Đặt phòng họp: không cho hai lịch trùng giờ trong cùng một phòng."""


def _minutes(text):
    hour, minute = text.split(":")
    return int(hour) * 60 + int(minute)


def can_book(bookings, new):
    if _minutes(new["start"]) >= _minutes(new["end"]):
        return False
    return not any(b["room"] == new["room"] and _minutes(b["start"]) < _minutes(new["end"])
                   and _minutes(new["start"]) < _minutes(b["end"]) for b in bookings)
