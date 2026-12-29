"""Nhắc lịch họp."""
from times import to_minutes, to_text

LEAD = 15


def remind_at(booking):
    """Giờ gửi tin nhắc, trước giờ họp LEAD phút, không sớm hơn 00:00."""
    return to_text(max(0, to_minutes(booking["start"]) - LEAD))
