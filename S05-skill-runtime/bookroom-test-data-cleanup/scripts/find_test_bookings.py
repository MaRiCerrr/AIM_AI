"""Tìm booking test cũ trên staging. Chỉ đọc, không ghi file, không gọi mạng.

Chạy ở thư mục gốc của dự án, sau khi skill đã nằm trong .claude/skills/:
  python .claude/skills/bookroom-test-data-cleanup/scripts/find_test_bookings.py --before 2026-12-01

Booking được xóa khi có is_test là true và kết thúc trước mốc ngày. Mốc ngày không được sau hôm nay.
Mã thoát: 0 xong, 1 bị từ chối, 2 thiếu tham số, sai thư mục hoặc không đọc được dữ liệu."""
import argparse, hashlib, json, sys
from datetime import date, datetime
from pathlib import Path

DATA = Path("data") / "staging" / "bookings.json"  # cố định, không có tham số chọn môi trường


class Refused(Exception):
    pass


def parse_day(text):
    try:
        day = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise Refused(f"mốc ngày {text!r} sai, phải có dạng YYYY-MM-DD")
    if day > date.today():
        raise Refused(f"mốc ngày {day} nằm sau hôm nay, có thể xóa nhầm booking đang dùng")
    return day


def split(bookings, day):
    """Chia booking cũ thành (sẽ xóa, chưa gắn nhãn test)."""
    old = [b for b in bookings if datetime.fromisoformat(b["end"]).date() < day]
    return [b for b in old if b["is_test"] is True], [b for b in old if b["is_test"] is not True]


def list_code(day, targets):
    """Mã của đúng danh sách này. Dữ liệu hoặc mốc ngày đổi thì mã đổi."""
    text = json.dumps([str(day), targets], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def show(b):
    return f"- {b['id']} | {b['end'][:10]} | {b['room']} | {b['customer']} | {b['title']}"


def run(work, extra=()):
    """Đọc tham số và dữ liệu, gọi work(args, bookings), đổi lỗi thành thông báo và mã thoát."""
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(allow_abbrev=False)
    for name in ("--before", *extra):
        ap.add_argument(name, required=True)
    args = ap.parse_args()
    try:
        work(args, json.loads(DATA.read_text(encoding="utf-8")))
    except Refused as e:
        print(f"TỪ CHỐI, chưa xóa gì: {e}")
        sys.exit(1)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"LỖI: không đọc hoặc ghi được {DATA}. Chưa xóa gì. Kiểm tra lại thư mục đang đứng và dữ liệu. ({e!r})")
        sys.exit(2)


def main(args, bookings):
    day = parse_day(args.before)
    targets, unlabelled = split(bookings, day)
    print(f"Staging, kết thúc trước {day}. Chưa xóa gì.\n")
    print(f"Booking test sẽ xóa: {len(targets)}", *map(show, targets), sep="\n")
    print(f"\nMã danh sách: {list_code(day, targets) if targets else 'không có, vì không có gì để xóa'}")
    print(f"\nBooking cũ chưa gắn nhãn test, không xóa: {len(unlabelled)}", *map(show, unlabelled), sep="\n")


if __name__ == "__main__":
    run(main)
