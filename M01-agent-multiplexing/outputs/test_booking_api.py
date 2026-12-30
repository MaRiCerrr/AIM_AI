import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api_service import booking_api
import unittest


class TestBookingApi(unittest.TestCase):

    def setUp(self):
        booking_api.reset_store()

    def test_create_booking_success(self):
        status, data = booking_api.create_booking(
            "P101", "Alice", 9, 11, "Team Meeting", 5
        )
        self.assertEqual(status, 201)
        self.assertEqual(data["id"], "BK-001")
        self.assertEqual(data["room_id"], "P101")
        self.assertEqual(data["status"], "confirmed")

    def test_create_booking_invalid_room(self):
        status, data = booking_api.create_booking(
            "P999", "Alice", 9, 11, "Team Meeting"
        )
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_create_booking_invalid_types(self):
        status, data = booking_api.create_booking(
            "P101", "Alice", "9", 11, "Team Meeting"
        )
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_create_booking_invalid_hour_range(self):
        status, data = booking_api.create_booking(
            "P101", "Alice", 7, 10, "Team Meeting"
        )
        self.assertEqual(status, 400)

        status, data = booking_api.create_booking(
            "P101", "Alice", 10, 22, "Team Meeting"
        )
        self.assertEqual(status, 400)

        status, data = booking_api.create_booking(
            "P101", "Alice", 12, 10, "Team Meeting"
        )
        self.assertEqual(status, 400)

    def test_create_booking_conflict(self):
        booking_api.create_booking("P101", "Alice", 9, 12, "Meeting 1")
        status, data = booking_api.create_booking(
            "P101", "Bob", 10, 13, "Meeting 2"
        )
        self.assertEqual(status, 409)
        self.assertIn("error", data)

    def test_get_booking_found_and_not_found(self):
        _, created = booking_api.create_booking(
            "P102", "Alice", 14, 16, "Sync"
        )
        booking_id = created["id"]

        status, data = booking_api.get_booking(booking_id)
        self.assertEqual(status, 200)
        self.assertEqual(data["id"], booking_id)

        status_nf, data_nf = booking_api.get_booking("BK-999")
        self.assertEqual(status_nf, 404)
        self.assertIn("error", data_nf)

    def test_list_bookings_filters(self):
        booking_api.create_booking("P101", "Alice", 9, 10, "M1")
        _, b2 = booking_api.create_booking("P102", "Bob", 10, 11, "M2")
        booking_api.cancel_booking(b2["id"], "Cancelled reason")

        status, data = booking_api.list_bookings(room_id="P101")
        self.assertEqual(status, 200)
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["room_id"], "P101")

        status, data = booking_api.list_bookings(status="cancelled")
        self.assertEqual(status, 200)
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["status"], "cancelled")

    def test_cancel_booking_success_and_not_found(self):
        _, created = booking_api.create_booking(
            "P201", "Charlie", 13, 15, "Workshop"
        )
        booking_id = created["id"]

        status, data = booking_api.cancel_booking(booking_id, "Change plan")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "cancelled")
        self.assertEqual(data["cancel_reason"], "Change plan")

        status_nf, data_nf = booking_api.cancel_booking("BK-888", "No reason")
        self.assertEqual(status_nf, 404)
        self.assertIn("error", data_nf)

    def test_check_availability(self):
        booking_api.create_booking("P101", "Alice", 9, 12, "Meeting")

        status, data = booking_api.check_availability("P101", 10, 11)
        self.assertEqual(status, 200)
        self.assertFalse(data["available"])

        status, data = booking_api.check_availability("P101", 13, 15)
        self.assertEqual(status, 200)
        self.assertTrue(data["available"])

        status, data = booking_api.check_availability("P101", 12, 10)
        self.assertEqual(status, 400)
        self.assertIn("error", data)


if __name__ == "__main__":
    unittest.main()
