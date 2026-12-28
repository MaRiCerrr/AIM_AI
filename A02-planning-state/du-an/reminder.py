"""Nhắc lịch họp sắp bắt đầu."""


def to_min(t):
    parts = t.split(":")
    return int(parts[0]) * 60 + int(parts[1])


def upcoming(bookings, now, within=15):
    """Các lịch bắt đầu trong vòng within phút tới."""
    return [b for b in bookings if 0 <= to_min(b["start"]) - to_min(now) <= within]
