"""Xóa đúng danh sách booking test mà find_test_bookings.py vừa in ra. Chỉ làm trên staging, không gọi mạng.

Chạy ở thư mục gốc của dự án, sau khi skill đã nằm trong .claude/skills/:
  python .claude/skills/bookroom-test-data-cleanup/scripts/delete_test_bookings.py --before 2026-12-01 --code 1a2b3c4d

Script tự tìm lại danh sách và so với mã. Mã không khớp thì từ chối, vì dữ liệu đã đổi so với lúc người dùng xem.
Trước khi xóa, script chép dữ liệu cũ sang bookings.<mã>.bak.json cùng thư mục.
Mã thoát giống find_test_bookings.py."""
import os, sys

sys.dont_write_bytecode = True  # không để lại __pycache__ trong thư mục skill
from find_test_bookings import DATA, Refused, json, list_code, parse_day, run, split


def main(args, bookings):
    day = parse_day(args.before)
    targets, _ = split(bookings, day)
    if not targets:
        raise Refused("không có booking test nào trước mốc này")
    if args.code != list_code(day, targets):
        raise Refused("mã danh sách không khớp với dữ liệu hiện tại, hãy tìm lại rồi cho người dùng xem lại")
    ids = {b["id"] for b in targets}
    backup, new = DATA.with_name(f"bookings.{args.code}.bak.json"), DATA.with_name("bookings.new.json")
    backup.write_bytes(DATA.read_bytes())
    # Ghi ra file mới rồi mới thay, để lỗi giữa chừng không làm hỏng dữ liệu
    left = [b for b in bookings if b["id"] not in ids]
    new.write_text(json.dumps(left, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(new, DATA)
    print(f"ĐÃ XÓA {len(ids)} booking test trên staging: {', '.join(sorted(ids))}")
    print(f"Bản sao trước khi xóa: {backup.as_posix()}")


if __name__ == "__main__":
    run(main, ["--code"])
