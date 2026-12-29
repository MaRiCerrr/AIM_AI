"""Tin nhắn xác nhận đặt phòng."""
import configparser
from pathlib import Path

from fees import invoice
from report import busiest_room, minutes_by_room, rooms_used
from times import to_minutes, to_text

CONFIG = Path(__file__).parent / "config.ini"


def confirmation(room, start, minutes):
    """Nội dung tin xác nhận gửi cho người đặt."""
    end = to_text(to_minutes(start) + minutes)
    return f"Phòng {room}, {start} đến {end} ({minutes} phút)"


def summary(bookings):
    """Tin tóm tắt cuối ngày."""
    minutes = sum(minutes_by_room(bookings).values())
    return f"{len(bookings)} lịch, {minutes // 60} giờ {minutes % 60} phút, dùng nhiều nhất: {busiest_room(bookings)}"


def invoice_text(bookings):
    """Tin báo tiền phòng cuối tháng."""
    return f"{len(bookings)} lịch, tổng {invoice(bookings)} nghìn đồng, phòng: {', '.join(rooms_used(bookings))}"


def channel():
    """Kênh nhận tin, khai trong config.ini."""
    config = configparser.ConfigParser()
    config.read(CONFIG, encoding="utf-8")
    return config.get("notify", "channel", fallback="chung")
