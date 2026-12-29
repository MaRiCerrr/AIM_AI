"""Sinh dữ liệu log nặng ngữ cảnh và cấu hình repo cho bài A07 (BookRoom v2.4.1)."""
from pathlib import Path
import random

ROOT = Path(__file__).parent / "du-lieu"
LOGS_DIR = ROOT / "logs"
REPO_DIR = ROOT / "repo"


def _ts(hour: int, minute: int, second: int, ms: int = 0) -> str:
    return f"2026-12-29T{hour:02d}:{minute:02d}:{second:02d}.{ms:03d}Z"


def build_api_gateway_log() -> list[str]:
    rng = random.Random(4071)
    lines: list[str] = []
    endpoints = ["/api/rooms", "/api/rooms/R-102", "/api/bookings", "/api/health", "/api/search?cap=10"]
    statuses = [200, 200, 200, 200, 201, 204]

    for i in range(1, 1201):
        minute = (i // 20) % 60
        sec = (i * 3) % 60
        ms = rng.randint(10, 990)
        ts = _ts(8 + (i // 1200), minute, sec, ms)
        req_id = f"req-{10000 + i}"

        if i == 612:
            lines.append(f"{ts} INFO  deploy service=bookroom-api version=2.4.1 status=ready workers=4")
        elif i == 620:
            lines.append(f"{ts} WARN  db-pool active=18/20 waiting=4 job=expiry-sweeper held_ms=8200")
        elif i == 625:
            lines.append(f"{ts} WARN  db-pool active=20/20 waiting=11 job=expiry-sweeper held_ms=9400")
        elif i == 628:
            lines.append(f"{ts} ERROR req={req_id} route=POST /api/bookings status=503 reason=db_pool_exhausted wait_ms=5002 pool=20/20")
        elif i == 631:
            lines.append(f"{ts} ERROR req={req_id} route=GET /api/rooms status=503 reason=db_pool_exhausted wait_ms=5001 pool=20/20")
        elif i == 634:
            lines.append(f"{ts} ERROR req={req_id} route=POST /api/bookings status=503 reason=db_pool_exhausted wait_ms=5004 pool=20/20")
        elif i == 636:
            lines.append(f"{ts} INFO  ops action=pause_job job=expiry-sweeper reason=mitigate_pool_starvation")
        elif i == 640:
            lines.append(f"{ts} INFO  db-pool active=6/20 waiting=0 recovered=true")
        else:
            ep = rng.choice(endpoints)
            code = rng.choice(statuses)
            lat = rng.randint(18, 95)
            lines.append(f"{ts} INFO  req={req_id} route=GET {ep} status={code} latency_ms={lat}")
    return lines


def build_booking_worker_log() -> list[str]:
    rng = random.Random(4072)
    lines: list[str] = []
    rooms = ["R-101", "R-102", "R-201", "R-204", "R-305"]

    for i in range(1, 1201):
        minute = (i // 20) % 60
        sec = (i * 3) % 60
        ms = rng.randint(10, 990)
        ts = _ts(8 + (i // 1200), minute, sec, ms)
        job_id = f"job-{20000 + i}"
        room = rng.choice(rooms)

        if i == 742:
            lines.append(f"{ts} WARN  job={job_id} task=confirm_booking booking_id=BK-8841 attempt=1/3 error=timeout_waiting_db idempotency_key=NONE")
        elif i == 745:
            lines.append(f"{ts} WARN  job={job_id} task=confirm_booking booking_id=BK-8841 attempt=2/3 action=retry idempotency_key=NONE")
        elif i == 748:
            lines.append(f"{ts} ERROR job={job_id} task=confirm_booking booking_id=BK-8841 attempt=2/3 error=duplicate_key constraint=uq_room_slot_active room=R-204")
        elif i == 751:
            lines.append(f"{ts} ERROR job={job_id} task=confirm_booking booking_id=BK-8841 attempt=3/3 status=dead_letter reason=duplicate_booking_on_retry_without_idempotency_key")
        elif i == 754:
            lines.append(f"{ts} WARN  job={job_id} task=notify_user booking_id=BK-8841 skipped=true reason=booking_dead_letter")
        else:
            dur = rng.randint(12, 88)
            lines.append(f"{ts} INFO  job={job_id} task=sync_calendar room={room} status=ok duration_ms={dur}")
    return lines


CONFIG_YAML = """service: bookroom
deploy_version: "2.4.1"
database:
  db_pool_max: 20
  acquire_timeout_ms: 5000
workers:
  expiry_sweeper_enabled: true
  expiry_sweeper_interval_seconds: 10
  expiry_sweeper_uses_shared_pool: true
  confirm_booking_retry_max: 3
  confirm_booking_require_idempotency_key: false
"""

CHANGELOG_MD = """# BookRoom Changelog

## 2.4.1 (2026-12-29)
- Thêm job `expiry-sweeper` chạy mỗi 10 giây, dùng chung `db_pool_max` (20 kết nối) với API chính và giữ kết nối trong lúc quét.
- Chưa bật kiểm tra `confirm_booking_require_idempotency_key` (đang để `false` để tương thích ngược).

## 2.4.0 (2026-12-20)
- Tách worker `sync_calendar` ra hàng đợi riêng.
"""


def generate() -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    REPO_DIR.mkdir(parents=True, exist_ok=True)
    (LOGS_DIR / "api-gateway.log").write_text("\n".join(build_api_gateway_log()) + "\n", encoding="utf-8")
    (LOGS_DIR / "booking-worker.log").write_text("\n".join(build_booking_worker_log()) + "\n", encoding="utf-8")
    (REPO_DIR / "config.yaml").write_text(CONFIG_YAML, encoding="utf-8")
    (REPO_DIR / "CHANGELOG.md").write_text(CHANGELOG_MD, encoding="utf-8")
    print("Đã tạo dữ liệu trong:", ROOT)


if __name__ == "__main__":
    generate()
