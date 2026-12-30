"""Dịch vụ API đặt phòng họp trong bộ nhớ (đối tượng mẫu cho bài M01)."""

VALID_ROOMS = ("P101", "P102", "P201", "P202")
_bookings = {}
_next_id = 1


def reset_store():
    global _next_id
    _bookings.clear()
    _next_id = 1


def _has_conflict(room_id, start_hour, end_hour):
    for booking in _bookings.values():
        if booking["room_id"] != room_id or booking["status"] != "confirmed":
            continue
        if start_hour <= booking["end_hour"] and end_hour >= booking["start_hour"]:
            return True
    return False


def create_booking(room_id, organizer, start_hour, end_hour, title, attendees=1):
    global _next_id
    if room_id not in VALID_ROOMS:
        return 400, {"error": f"Phòng không hợp lệ: {room_id}"}
    if not isinstance(start_hour, int) or not isinstance(end_hour, int):
        return 400, {"error": "Giờ bắt đầu và kết thúc phải là số nguyên"}
    if start_hour < 8 or end_hour > 20 or start_hour >= end_hour:
        return 400, {"error": "Khung giờ hợp lệ là 8..20 và start_hour < end_hour"}
    if _has_conflict(room_id, start_hour, end_hour):
        return 409, {"error": f"Phòng {room_id} đã có lịch trong khung {start_hour}-{end_hour}"}

    booking_id = f"BK-{_next_id:03d}"
    _next_id += 1
    booking = {
        "id": booking_id,
        "room_id": room_id,
        "organizer": organizer,
        "start_hour": start_hour,
        "end_hour": end_hour,
        "title": title,
        "attendees": attendees,
        "status": "confirmed",
        "cancel_reason": "",
    }
    _bookings[booking_id] = booking
    return 201, booking


def get_booking(booking_id):
    booking = _bookings.get(booking_id)
    if booking is None:
        return 404, {"error": f"Không tìm thấy đặt phòng {booking_id}"}
    return 200, booking


def list_bookings(room_id=None, status=None):
    results = []
    for booking in _bookings.values():
        if room_id is not None and booking["room_id"] != room_id:
            continue
        if status is not None and booking["status"] != status:
            continue
        results.append(booking)
    return 200, {"items": results, "total": len(results)}


def cancel_booking(booking_id, reason=""):
    booking = _bookings.get(booking_id)
    if booking is None:
        return 404, {"error": f"Không tìm thấy đặt phòng {booking_id}"}
    booking["status"] = "cancelled"
    booking["cancel_reason"] = reason
    return 200, booking


def check_availability(room_id, start_hour, end_hour):
    if not isinstance(start_hour, int) or not isinstance(end_hour, int) or start_hour >= end_hour:
        return 400, {"error": "Khung giờ không hợp lệ"}
    available = not _has_conflict(room_id, start_hour, end_hour)
    return 200, {
        "room_id": room_id,
        "start_hour": start_hour,
        "end_hour": end_hour,
        "available": available,
    }
