"""Báo cáo số phút sử dụng của từng phòng."""


def minutes_by_room(bookings):
    total = {}
    for b in bookings:
        start_hour, start_minute = b["start"].split(":")
        end_hour, end_minute = b["end"].split(":")
        used = (int(end_hour) * 60 + int(end_minute)) - (int(start_hour) * 60 + int(start_minute))
        total[b["room"]] = total.get(b["room"], 0) + used
    return total
