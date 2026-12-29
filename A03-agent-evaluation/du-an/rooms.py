"""Danh sách phòng họp và số chỗ ngồi."""

ROOMS = {"Sao Khuê": 20, "Sao Mai": 6, "Sao Hôm": 10}


def fits(people):
    """Các phòng đủ chỗ cho số người, phòng nhỏ đứng trước."""
    return sorted((r for r in ROOMS if ROOMS[r] >= people), key=ROOMS.get)
