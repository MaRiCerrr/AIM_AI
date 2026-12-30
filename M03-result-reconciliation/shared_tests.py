"""Bộ test chấp nhận dùng chung (shared tests) kiểm tra kết quả sau khi hòa giải M03."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from integrated_api import IntegratedBookingAPI


def run_shared_tests(final_api_spec: dict[str, Any]) -> dict[str, Any]:
    """Chạy 8 bài test tích hợp chung trên `IntegratedBookingAPI` theo spec cuối cùng."""
    spec = final_api_spec["api_spec"]
    results: list[dict[str, Any]] = []

    def check(name: str, passed: bool, detail: str) -> None:
        results.append({"name": name, "passed": bool(passed), "detail": detail})

    api = IntegratedBookingAPI(spec)
    payload_base = {
        "room_id": "R-101",
        "user_id": "u-01",
        "start_time": "2026-12-31T09:00:00Z",
        "end_time": "2026-12-31T10:00:00Z",
    }

    # 1. Tạo mới trả 201 Created và dùng snake_case tương thích client v0.
    s1, b1 = api.post_booking(payload_base, idempotency_key="idem-a")
    check(
        "create_returns_201_snake_case",
        s1 == 201 and "booking_id" in b1 and "room_id" in b1,
        f"status={s1}, keys={sorted(b1.keys())}",
    )

    # 2. Gửi lặp cùng idempotency_key trả 200 OK và cùng booking_id (không tạo trùng).
    s2, b2 = api.post_booking(payload_base, idempotency_key="idem-a")
    check(
        "idempotent_replay_returns_200_same_id",
        s2 == 200 and b2.get("booking_id") == b1.get("booking_id"),
        f"status={s2}, same_id={b2.get('booking_id') == b1.get('booking_id')}",
    )

    # 3. Trùng lịch (người khác đặt chồng giờ) trả 409 Conflict kèm RFC 7807.
    s3, b3 = api.post_booking(
        {**payload_base, "user_id": "u-02", "start_time": "2026-12-31T09:30:00Z", "end_time": "2026-12-31T10:30:00Z"}
    )
    check(
        "overlap_returns_409_rfc7807",
        s3 == 409 and {"type", "title", "status", "detail"}.issubset(b3.keys()),
        f"status={s3}, keys={sorted(b3.keys())}",
    )

    # 4. Đặt liền kề [10:00, 11:00) sau [09:00, 10:00) phải thành công (half-open).
    s4, b4 = api.post_booking(
        {**payload_base, "user_id": "u-03", "start_time": "2026-12-31T10:00:00Z", "end_time": "2026-12-31T11:00:00Z"}
    )
    check(
        "back_to_back_booking_allowed",
        s4 == 201 and b4.get("booking_id") != b1.get("booking_id"),
        f"status={s4}, new_id={b4.get('booking_id')}",
    )

    # 5. Thiếu múi giờ UTC bị từ chối với 400 Bad Request.
    s5, _ = api.post_booking(
        {**payload_base, "start_time": "2026-12-31T12:00:00", "end_time": "2026-12-31T13:00:00"}
    )
    check("naive_timestamp_rejected_400", s5 == 400, f"status={s5}")

    # 6. Hủy đặt phòng là soft-cancel (giữ audit record, status='cancelled').
    b1_id = b1.get("booking_id")
    if b1_id:
        s6, b6 = api.delete_booking(b1_id)
        check(
            "cancel_is_soft_delete_audit_safe",
            s6 == 200 and b6.get("status") == "cancelled" and api.store.get(b1_id) is not None,
            f"status={s6}, record_status={b6.get('status')}",
        )
    else:
        check("cancel_is_soft_delete_audit_safe", False, "không tạo được booking_id ở bước 1")

    # 7. Đặt đồng thời 8 luồng cùng phòng & cùng giờ: chỉ đúng 1 luồng thành công (201), 7 luồng 409.
    def _race(i: int) -> int:
        status, _ = api.post_booking(
            {
                "room_id": "R-RACE",
                "user_id": f"u-race-{i}",
                "start_time": "2026-12-31T14:00:00Z",
                "end_time": "2026-12-31T15:00:00Z",
            }
        )
        return status

    with ThreadPoolExecutor(max_workers=8) as ex:
        statuses = list(ex.map(_race, range(8)))
    ok_count = statuses.count(201)
    conflict_count = statuses.count(409)
    check(
        "concurrent_double_booking_prevented",
        ok_count == 1 and conflict_count == 7,
        f"201={ok_count}, 409={conflict_count}",
    )

    # 8. Danh sách đặt phòng hỗ trợ pagination đúng theo spec (cursor trả next_cursor).
    s8, page1 = api.list_bookings(limit=1)
    next_cur = page1.get("next_cursor")
    s8b, page2 = api.list_bookings(limit=1, cursor=next_cur) if next_cur else (0, {})
    check(
        "pagination_cursor_works",
        s8 == 200 and s8b == 200 and next_cur is not None and len(page2.get("items", [])) == 1,
        f"status={s8}/{s8b}, next_cursor={next_cur}, page2_count={len(page2.get('items', []))}",
    )

    passed = sum(1 for r in results if r["passed"])
    return {
        "total": len(results),
        "passed": passed,
        "all_passed": passed == len(results),
        "checks": results,
    }
