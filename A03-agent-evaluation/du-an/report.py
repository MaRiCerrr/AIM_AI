"""Báo cáo sử dụng phòng họp."""
from times import duration


def minutes_by_room(bookings):
    """Tổng số phút đã đặt của từng phòng."""
    total = {}
    for b in bookings:
        total[b["room"]] = total.get(b["room"], 0) + duration(b["start"], b["end"])
    return total


def busiest_room(bookings):
    """Phòng có tổng số phút lớn nhất. Bằng nhau thì lấy phòng có lịch đứng trước trong danh sách, chưa có lịch thì trả về None."""
    total = minutes_by_room(bookings)
    return max(total, key=total.get) if total else None


def rooms_used(bookings):
    """Các phòng có lịch, xếp theo tên."""
    return sorted({b["room"] for b in bookings})
