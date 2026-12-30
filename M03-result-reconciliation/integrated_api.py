"""API handler thực thi được, đọc trực tiếp cấu hình từ reconciled/final_api_spec.json."""
from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
TARGET_REPO = HERE / "target_repo"
if str(TARGET_REPO) not in sys.path:
    sys.path.insert(0, str(TARGET_REPO))

from booking_store import BookingRecord, BookingStore  # noqa: E402


def _to_camel(snake: str) -> str:
    parts = snake.split("_")
    return parts[0] + "".join(p.capitalize() for p in parts[1:])


def _format_record(rec: BookingRecord, field_case: str) -> dict[str, Any]:
    data = {
        "booking_id": rec.booking_id,
        "room_id": rec.room_id,
        "user_id": rec.user_id,
        "start_time": rec.start_time,
        "end_time": rec.end_time,
        "status": rec.status,
    }
    if field_case == "camelCase":
        return {_to_camel(k): v for k, v in data.items()}
    return data


def _format_error(spec: dict[str, Any], status: int, title: str, detail: str) -> dict[str, Any]:
    if spec.get("error_envelope") == "rfc7807":
        return {
            "type": f"https://bookroom.local/errors/{status}",
            "title": title,
            "status": status,
            "detail": detail,
        }
    return {"error": detail}


class IntegratedBookingAPI:
    """Thực thi hợp đồng API đã hợp nhất (single source of truth)."""

    def __init__(self, spec: dict[str, Any], store: BookingStore | None = None) -> None:
        self.spec = dict(spec)
        self.store = store or BookingStore()

    def post_booking(self, payload: dict[str, Any], idempotency_key: str | None = None) -> tuple[int, dict[str, Any]]:
        fc = self.spec["field_case"]
        room_key = "roomId" if fc == "camelCase" else "room_id"
        user_key = "userId" if fc == "camelCase" else "user_id"
        start_key = "startTime" if fc == "camelCase" else "start_time"
        end_key = "endTime" if fc == "camelCase" else "end_time"

        try:
            room_id = payload[room_key]
            user_id = payload[user_key]
            start_time = payload[start_key]
            end_time = payload[end_key]
        except KeyError as e:
            return 400, _format_error(self.spec, 400, "Invalid Request", f"Thiếu trường bắt buộc: {e}")

        if self.spec.get("requires_utc_tz", True):
            if not (str(start_time).endswith("Z") or "+00:00" in str(start_time)):
                return 400, _format_error(self.spec, 400, "Invalid Timezone", "start_time phải ở định dạng ISO-8601 UTC")
            if not (str(end_time).endswith("Z") or "+00:00" in str(end_time)):
                return 400, _format_error(self.spec, 400, "Invalid Timezone", "end_time phải ở định dạng ISO-8601 UTC")

        # Áp dụng thật quy tắc interval_mode='closed' ([start, end]) nếu spec yêu cầu để kiểm thử hành vi chính xác.
        if self.spec.get("interval_mode") == "closed":
            from booking_store import parse_utc

            req_s, req_e = parse_utc(start_time), parse_utc(end_time)
            if req_e <= req_s:
                return 400, _format_error(self.spec, 400, "Invalid Time Range", "end_time phải lớn hơn start_time")
            for existing in self.store._records.values():
                if existing.room_id == room_id and existing.status == "confirmed":
                    if idempotency_key and existing.idempotency_key == idempotency_key:
                        continue
                    ex_s, ex_e = parse_utc(existing.start_time), parse_utc(existing.end_time)
                    if req_s <= ex_e and ex_s <= req_e:
                        status = int(self.spec["conflict_status"])
                        return status, _format_error(self.spec, status, "Booking Conflict", "Phòng trùng hoặc chạm biên khung giờ [start, end]")

        try:
            rec, is_replay = self.store.create(
                room_id=room_id,
                user_id=user_id,
                start_time=start_time,
                end_time=end_time,
                idempotency_key=idempotency_key,
            )
        except ValueError as e:
            return 400, _format_error(self.spec, 400, "Invalid Time Range", str(e))
        except RuntimeError:
            status = int(self.spec["conflict_status"])
            return status, _format_error(self.spec, status, "Booking Conflict", "Phòng đã được đặt trong khung giờ này")

        status = int(self.spec["idempotent_replay_status"]) if is_replay else int(self.spec["create_status"])
        return status, _format_record(rec, fc)

    def delete_booking(self, booking_id: str) -> tuple[int, dict[str, Any]]:
        if self.spec.get("cancel_mode") == "soft_cancel":
            rec = self.store.cancel(booking_id)
            if rec is None:
                return 404, _format_error(self.spec, 404, "Not Found", f"Không tìm thấy {booking_id}")
            return 200, _format_record(rec, self.spec["field_case"])
        # Hard delete branch (chỉ dùng khi cấu hình chọn hard_delete)
        removed = self.store._records.pop(booking_id, None)  # pragma: no cover
        if removed is None:
            return 404, _format_error(self.spec, 404, "Not Found", f"Không tìm thấy {booking_id}")
        return 204, {}

    def list_bookings(self, limit: int = 2, cursor: str | None = None, offset: int = 0) -> tuple[int, dict[str, Any]]:
        """GET /api/v1/bookings hỗ trợ cursor hoặc offset đúng theo spec đã hòa giải."""
        fc = self.spec["field_case"]
        records = sorted(self.store._records.values(), key=lambda r: r.booking_id)
        style = self.spec.get("pagination_style", "cursor")
        if style == "cursor":
            start = 0
            if cursor:
                for idx, r in enumerate(records):
                    if r.booking_id == cursor:
                        start = idx + 1
                        break
            page = records[start : start + limit]
            next_cursor = page[-1].booking_id if (start + limit) < len(records) and page else None
            return 200, {
                "items": [_format_record(r, fc) for r in page],
                "next_cursor": next_cursor,
            }
        page = records[offset : offset + limit]
        return 200, {
            "items": [_format_record(r, fc) for r in page],
            "offset": offset,
            "total": len(records),
        }
