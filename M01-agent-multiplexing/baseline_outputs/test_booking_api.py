import unittest
from api_service import booking_api


class TestBookingAPI(unittest.TestCase):

    def setUp(self):
        booking_api.reset_store()

    def test_create_booking_success(self):
        code, body = booking_api.create_booking(
            room_id="P101",
            organizer="Nguyen Van A",
            start_hour=9,
            end_hour=11,
            title="Hop Sprint",
            attendees=5
        )
        self.assertEqual(code, 201)
        self.assertEqual(body["id"], "BK-001")
        self.assertEqual(body["room_id"], "P101")
        self.assertEqual(body["status"], "confirmed")

    def test_create_booking_invalid_room(self):
        code, body = booking_api.create_booking(
            room_id="P999",
            organizer="Nguyen Van A",
            start_hour=9,
            end_hour=11,
            title="Hop Sai Phong"
        )
        self.assertEqual(code, 400)
        self.assertIn("error", body)

    def test_create_booking_invalid_hour_type(self):
        code, body = booking_api.create_booking(
            room_id="P101",
            organizer="Nguyen Van A",
            start_hour=9,
            end_hour=11.5,
            title="Hop Sai Kieu Gio"
        )
        self.assertEqual(code, 400)
        self.assertIn("error", body)

    def test_create_booking_out_of_range_or_invalid_range(self):
        # Ngoài khung giờ 8..20
        code1, _ = booking_api.create_booking(
            room_id="P101", organizer="A", start_hour=7, end_hour=10, title="T1"
        )
        self.assertEqual(code1, 400)

        # start_hour >= end_hour
        code2, _ = booking_api.create_booking(
            room_id="P101", organizer="A", start_hour=10, end_hour=10, title="T2"
        )
        self.assertEqual(code2, 400)

    def test_create_booking_conflict(self):
        # Đặt phòng lần đầu thành công
        booking_api.create_booking("P101", "A", 9, 12, "Hop 1")

        # Đặt trùng lịch
        code, body = booking_api.create_booking("P101", "B", 10, 11, "Hop 2")
        self.assertEqual(code, 409)
        self.assertIn("error", body)

    def test_get_booking_found_and_not_found(self):
        _, created = booking_api.create_booking("P101", "A", 9, 10, "Hop")
        b_id = created["id"]

        # Tìm thấy
        code_found, body_found = booking_api.get_booking(b_id)
        self.assertEqual(code_found, 200)
        self.assertEqual(body_found["id"], b_id)

        # Không tìm thấy
        code_not_found, _ = booking_api.get_booking("BK-999")
        self.assertEqual(code_not_found, 404)

    def test_list_bookings_filters(self):
        booking_api.create_booking("P101", "A", 9, 10, "Hop 1")
        _, b2 = booking_api.create_booking("P102", "B", 10, 11, "Hop 2")
        booking_api.cancel_booking(b2["id"], reason="Doi lich")

        # Lọc theo room_id
        code_room, body_room = booking_api.list_bookings(room_id="P101")
        self.assertEqual(code_room, 200)
        self.assertEqual(body_room["total"], 1)

        # Lọc theo status
        code_status, body_status = booking_api.list_bookings(status="cancelled")
        self.assertEqual(code_status, 200)
        self.assertEqual(body_status["total"], 1)

    def test_cancel_booking(self):
        _, created = booking_api.create_booking("P101", "A", 9, 10, "Hop")
        b_id = created["id"]

        # Hủy thành công
        code_ok, body_ok = booking_api.cancel_booking(b_id, reason="Khong hop nua")
        self.assertEqual(code_ok, 200)
        self.assertEqual(body_ok["status"], "cancelled")
        self.assertEqual(body_ok["cancel_reason"], "Khong hop nua")

        # Hủy không thành công (không tìm thấy)
        code_404, _ = booking_api.cancel_booking("BK-999")
        self.assertEqual(code_404, 404)

    def test_check_availability(self):
        booking_api.create_booking("P101", "A", 9, 11, "Hop")

        # Kiểm tra khung giờ bận
        code_busy, body_busy = booking_api.check_availability("P101", 10, 12)
        self.assertEqual(code_busy, 200)
        self.assertFalse(body_busy["available"])

        # Kiểm tra khung giờ rảnh
        code_free, body_free = booking_api.check_availability("P101", 13, 15)
        self.assertEqual(code_free, 200)
        self.assertTrue(body_free["available"])

        # Kiểm tra khung giờ sai
        code_err, _ = booking_api.check_availability("P101", 12, 10)
        self.assertEqual(code_err, 400)


if __name__ == "__main__":
    unittest.main()
