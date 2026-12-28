"""Tìm khoảng trống trong ngày của một phòng."""


def free_slots(bookings, room, open_at="08:00", close_at="18:00", at_least=30):
    """Các khoảng trống dài từ at_least phút, dạng (giờ bắt đầu, giờ kết thúc)."""
    def m(t):
        return int(t.split(":")[0]) * 60 + int(t.split(":")[1])

    slots, last = [], open_at
    for b in sorted((b for b in bookings if b["room"] == room), key=lambda b: m(b["start"])):
        if m(b["start"]) - m(last) >= at_least:
            slots.append((last, b["start"]))
        last = max(last, b["end"], key=m)
    if m(close_at) - m(last) >= at_least:
        slots.append((last, close_at))
    return slots
