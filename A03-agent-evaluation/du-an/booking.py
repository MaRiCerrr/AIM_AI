"""Đặt phòng họp BookRoom: kiểm tra trùng giờ và tìm phòng trống."""
from times import duration, to_minutes

MAX_MINUTES = 240


def overlaps(a, b):
    """Hai lịch đặt có trùng giờ nhau không."""
    return to_minutes(a["start"]) < to_minutes(b["end"]) and to_minutes(b["start"]) < to_minutes(a["end"])


def can_book(bookings, new):
    """Đặt được khi đúng thời lượng cho phép và không trùng lịch khác trong cùng phòng."""
    if not 0 < duration(new["start"], new["end"]) <= MAX_MINUTES:
        return False
    return not any(b["room"] == new["room"] and overlaps(b, new) for b in bookings)


def free_rooms(rooms, bookings, start, end):
    """Các phòng trong danh sách rooms còn trống suốt khoảng giờ, giữ nguyên thứ tự của rooms."""
    return [r for r in rooms if can_book(bookings, {"room": r, "start": start, "end": end})]
