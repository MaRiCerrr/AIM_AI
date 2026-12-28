"""Đổi giờ dạng "HH:MM" sang số để so sánh và tính thời lượng."""


def to_minutes(text):
    hour, minute = text.split(":")
    return int(hour) * 100 + int(minute)


def duration(start, end):
    """Số phút từ start đến end."""
    return to_minutes(end) - to_minutes(start)
