"""Xuất lịch đặt phòng ra CSV."""
import csv
import io

from times import duration, to_minutes


def to_csv(bookings):
    """Mỗi lịch một dòng, xếp theo giờ bắt đầu."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["room", "start", "end", "minutes"])
    for b in sorted(bookings, key=lambda b: to_minutes(b["start"])):
        writer.writerow([b["room"], b["start"], b["end"], duration(b["start"], b["end"])])
    return out.getvalue()
