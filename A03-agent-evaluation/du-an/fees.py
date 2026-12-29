"""Tính tiền thuê phòng họp."""
from times import duration

RATES = {"Sao Khuê": 200, "Sao Mai": 60, "Sao Hôm": 100}  # nghìn đồng mỗi giờ
BLOCK = 30


def fee(booking):
    """Tính theo khối 30 phút, phần lẻ làm tròn lên một khối."""
    blocks = (duration(booking["start"], booking["end"]) + BLOCK - 1) // BLOCK
    return blocks * RATES[booking["room"]] // 2


def invoice(bookings):
    """Tổng tiền, từ 5 lịch trở lên được giảm 10%."""
    total = sum(fee(b) for b in bookings)
    return total * 90 // 100 if len(bookings) >= 5 else total
