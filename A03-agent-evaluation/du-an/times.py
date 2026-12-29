"""Đổi giờ dạng "HH:MM" sang số phút và ngược lại."""


def to_minutes(text):
    hour, minute = text.split(":")
    return int(hour) * 60 + int(minute)


def to_text(minutes):
    return f"{minutes // 60:02}:{minutes % 60:02}"


def duration(start, end):
    """Số phút từ start đến end."""
    return to_minutes(end) - to_minutes(start)
