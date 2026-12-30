"""Kho dữ liệu đặt phòng hiện có (v0) — nguồn sự thật để kiểm chứng các claim factual."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import threading
from typing import Any


@dataclass(frozen=True)
class BookingRecord:
    booking_id: str
    room_id: str
    user_id: str
    start_time: str  # ISO-8601 UTC (có hậu tố 'Z' hoặc '+00:00')
    end_time: str    # ISO-8601 UTC
    status: str      # "confirmed" | "cancelled"
    idempotency_key: str | None = None


def parse_utc(value: str) -> datetime:
    """Parse chuỗi ISO-8601 và bắt buộc phải có thông tin múi giờ UTC."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"Thiếu múi giờ UTC trong timestamp: {value}")
    return dt.astimezone(timezone.utc)


def intervals_overlap(start_a: str, end_a: str, start_b: str, end_b: str) -> bool:
    """Quy tắc nửa mở [start, end): hai lượt đặt liền kề (end_a == start_b) KHÔNG trùng nhau."""
    a0, a1 = parse_utc(start_a), parse_utc(end_a)
    b0, b1 = parse_utc(start_b), parse_utc(end_b)
    return a0 < b1 and b0 < a1


class BookingStore:
    """Store in-memory có khóa luồng (threading.Lock) và lưu trữ idempotency_key ở mức dữ liệu."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, BookingRecord] = {}
        self._by_idempotency: dict[str, str] = {}
        self._seq = 0

    def has_conflict(self, room_id: str, start_time: str, end_time: str) -> bool:
        for rec in self._records.values():
            if rec.room_id == room_id and rec.status == "confirmed":
                if intervals_overlap(rec.start_time, rec.end_time, start_time, end_time):
                    return True
        return False

    def create(
        self,
        room_id: str,
        user_id: str,
        start_time: str,
        end_time: str,
        idempotency_key: str | None = None,
    ) -> tuple[BookingRecord, bool]:
        """Trả về (record, is_replay). Lưu ý: BookingStore KHÔNG hỗ trợ soft-delete tự động."""
        if parse_utc(end_time) <= parse_utc(start_time):
            raise ValueError("end_time phải lớn hơn start_time")
        with self._lock:
            if idempotency_key and idempotency_key in self._by_idempotency:
                return self._records[self._by_idempotency[idempotency_key]], True
            if self.has_conflict(room_id, start_time, end_time):
                raise RuntimeError("conflict")
            self._seq += 1
            bid = f"bk-{self._seq:04d}"
            rec = BookingRecord(
                booking_id=bid,
                room_id=room_id,
                user_id=user_id,
                start_time=start_time,
                end_time=end_time,
                status="confirmed",
                idempotency_key=idempotency_key,
            )
            self._records[bid] = rec
            if idempotency_key:
                self._by_idempotency[idempotency_key] = bid
            return rec, False

    def get(self, booking_id: str) -> BookingRecord | None:
        return self._records.get(booking_id)

    def cancel(self, booking_id: str) -> BookingRecord | None:
        """Hủy đặt phòng bằng cách chuyển status -> 'cancelled' (giữ bản ghi để audit)."""
        with self._lock:
            rec = self._records.get(booking_id)
            if rec is None:
                return None
            updated = BookingRecord(
                booking_id=rec.booking_id,
                room_id=rec.room_id,
                user_id=rec.user_id,
                start_time=rec.start_time,
                end_time=rec.end_time,
                status="cancelled",
                idempotency_key=rec.idempotency_key,
            )
            self._records[booking_id] = updated
            return updated

    def snapshot_facts(self) -> dict[str, Any]:
        return {
            "has_thread_lock": True,
            "supports_idempotency_key": True,
            "interval_mode": "half_open",
            "requires_utc_tz": True,
            "cancel_mode": "soft_cancel",
        }
