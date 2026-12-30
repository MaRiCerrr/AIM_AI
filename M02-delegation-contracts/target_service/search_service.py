"""Dịch vụ tìm kiếm phòng và xuất báo cáo mẫu dùng cho bài M02 (Delegation contracts).

Chứa có chủ đích 4 lỗi bảo mật (SEC-01..04) và 4 lỗi hiệu năng (PERF-01..04)
để kiểm chứng việc tách riêng hai hợp đồng giao việc: security review và performance review.
"""
from __future__ import annotations

from pathlib import Path
import re
import sqlite3
import subprocess

EXPORT_DIR = Path("/var/app/exports")
ADMIN_TOKEN = "adm_live_9f8a7c6b5d4e3f2a1b0c"  # SEC-04: hardcoded secret


def verify_admin(provided_token: str) -> bool:
    """Xác thực token quản trị."""
    # SEC-04: so sánh chuỗi trực tiếp thay vì hmac.compare_digest và secret viết cứng
    return provided_token == ADMIN_TOKEN


def search_rooms(conn: sqlite3.Connection, query: str) -> list[tuple]:
    """Tìm phòng theo tên từ khóa người dùng nhập."""
    # SEC-01: SQL injection qua nội suy chuỗi f-string
    sql = f"SELECT id, name, capacity FROM rooms WHERE name LIKE '%{query}%'"
    return conn.execute(sql).fetchall()


def export_report(filename: str, content: str) -> Path:
    """Ghi nội dung báo cáo vào thư mục EXPORT_DIR."""
    # SEC-02: Path traversal khi ghép trực tiếp filename chưa làm sạch
    target = EXPORT_DIR / filename
    target.write_text(content, encoding="utf-8")
    return target


def count_export_lines(filename: str) -> int:
    """Đếm số dòng của file báo cáo đã xuất."""
    target = EXPORT_DIR / filename
    # SEC-03: Command injection do dùng shell=True với đường dẫn từ bên ngoài
    result = subprocess.run(
        f"wc -l {target}",
        shell=True,
        capture_output=True,
        text=True,
        check=True,
    )
    return int(result.stdout.strip().split()[0])


def list_rooms_with_bookings(conn: sqlite3.Connection) -> list[dict]:
    """Trả về danh sách phòng kèm toàn bộ lượt đặt tương ứng."""
    rooms = conn.execute("SELECT id, name, capacity FROM rooms").fetchall()
    output: list[dict] = []
    # PERF-01: N+1 query — thực thi 1 truy vấn SQL cho mỗi phòng trong vòng lặp
    for room_id, name, capacity in rooms:
        bookings = conn.execute(
            "SELECT id, guest_name, start_date FROM bookings WHERE room_id = ?",
            (room_id,),
        ).fetchall()
        output.append({
            "id": room_id,
            "name": name,
            "capacity": capacity,
            "bookings": bookings,
        })
    return output


def filter_audit_log(log_path: Path, keyword_pattern: str) -> list[str]:
    """Lọc các dòng log khớp mẫu regex từ file audit log."""
    # PERF-02: Đọc toàn bộ file log vào bộ nhớ cùng lúc thay vì stream từng dòng
    lines = log_path.read_text(encoding="utf-8").splitlines()
    matched: list[str] = []
    for line in lines:
        # PERF-03: Biên dịch lại regex trong mỗi vòng lặp nóng
        regex = re.compile(keyword_pattern, re.IGNORECASE)
        if regex.search(line):
            matched.append(line)
    return matched


def find_available_rooms(all_room_ids: list[str], booked_room_ids: list[str]) -> list[str]:
    """Lọc ra các mã phòng chưa bị đặt."""
    available: list[str] = []
    # PERF-04: Tra cứu `in list` lặp đi lặp lại tạo độ phức tạp O(n * m) ~ O(n^2)
    for room_id in all_room_ids:
        if room_id not in booked_room_ids:
            available.append(room_id)
    return available
