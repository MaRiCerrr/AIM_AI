# Tài liệu API Đặt phòng họp

## 1. Tổng quan
Dịch vụ API đặt phòng họp lưu trữ dữ liệu trong bộ nhớ (in-memory), cung cấp các chức năng tạo, tra cứu, liệt kê, hủy và kiểm tra lịch trống của phòng họp.

### Danh sách phòng hợp lệ (`VALID_ROOMS`)
* `P101`
* `P102`
* `P201`
* `P202`

---

## 2. Mô tả chi tiết API

### `create_booking(room_id, organizer, start_hour, end_hour, title, attendees=1)`
Tạo một lịch đặt phòng mới.

* **Tham số:**
  * `room_id` (str): Mã phòng (phải thuộc `VALID_ROOMS`).
  * `organizer` (str): Người tổ chức.
  * `start_hour` (int): Giờ bắt đầu (từ 8 trở lên).
  * `end_hour` (int): Giờ kết thúc (đến 20, và `start_hour < end_hour`).
  * `title` (str): Tiêu đề cuộc họp.
  * `attendees` (int, tùy chọn): Số lượng người tham gia (mặc định: `1`).
* **Mã trạng thái trả về:**
  * `201 Created`: Trả về đối tượng đặt phòng được tạo thành công kèm theo `id` (định dạng `BK-001`, `BK-002`,...).
  * `400 Bad Request`: `room_id` không hợp lệ, giờ không phải số nguyên, hoặc khung giờ ngoài phạm vi `8..20` (`start_hour < end_hour`).
  * `409 Conflict`: Phòng đã có lịch đặt (`confirmed`) bị trùng trong khung giờ yêu cầu.

---

### `get_booking(booking_id)`
Lấy thông tin chi tiết của một lịch đặt phòng dựa vào mã đặt phòng.

* **Tham số:**
  * `booking_id` (str): Mã đặt phòng (ví dụ: `BK-001`).
* **Mã trạng thái trả về:**
  * `200 OK`: Trả về đối tượng đặt phòng.
  * `404 Not Found`: Không tìm thấy `booking_id`.

---

### `list_bookings(room_id=None, status=None)`
Liệt kê danh sách các lịch đặt phòng, hỗ trợ lọc theo phòng và trạng thái.

* **Tham số:**
  * `room_id` (str, tùy chọn): Lọc theo mã phòng.
  * `status` (str, tùy chọn): Lọc theo trạng thái (ví dụ: `confirmed`, `cancelled`).
* **Mã trạng thái trả về:**
  * `200 OK`: Trả về dictionary chứa danh sách kết quả (`items`) và tổng số lượng (`total`).

---

### `cancel_booking(booking_id, reason="")`
Hủy một lịch đặt phòng.

* **Tham số:**
  * `booking_id` (str): Mã đặt phòng.
  * `reason` (str, tùy chọn): Lý do hủy phòng (mặc định chuỗi rỗng).
* **Mã trạng thái trả về:**
  * `200 OK`: Trả về đối tượng đặt phòng sau khi cập nhật `status` thành `"cancelled"` và lưu `cancel_reason`.
  * `404 Not Found`: Không tìm thấy `booking_id`.

---

### `check_availability(room_id, start_hour, end_hour)`
Kiểm tra xem một phòng có trống trong khung giờ cụ thể hay không.

* **Tham số:**
  * `room_id` (str): Mã phòng.
  * `start_hour` (int): Giờ bắt đầu.
  * `end_hour` (int): Giờ kết thúc.
* **Mã trạng thái trả về:**
  * `200 OK`: Trả về kết quả kiểm tra với thông tin `room_id`, `start_hour`, `end_hour`, và cờ `available` (`True`/`False`).
  * `400 Bad Request`: Giờ bắt đầu/kết thúc không phải số nguyên hoặc `start_hour >= end_hour`.

---

## 3. Ví dụ sử dụng Python

```python
from booking_api import create_booking, get_booking, list_bookings, cancel_booking, check_availability, reset_store

# Đặt lại trạng thái bộ nhớ ban đầu
reset_store()

# 1. Kiểm tra lịch trống trước khi đặt
status, result = check_availability("P101", 9, 11)
print("Kiểm tra trống:", result)  # available: True

# 2. Tạo đặt phòng mới
status, booking = create_booking(
    room_id="P101",
    organizer="Nguyen Van A",
    start_hour=9,
    end_hour=11,
    title="Hop Sprint",
    attendees=5
)
print("Tạo đặt phòng (201):", booking)
booking_id = booking["id"]

# 3. Tra cứu chi tiết đặt phòng
status, detail = get_booking(booking_id)
print("Chi tiết đặt phòng:", detail)

# 4. Liệt kê các đặt phòng đã xác nhận
status, listing = list_bookings(room_id="P101", status="confirmed")
print("Danh sách phòng P101:", listing)

# 5. Hủy đặt phòng
status, cancelled = cancel_booking(booking_id, reason="Thay đổi lịch họp")
print("Hủy đặt phòng:", cancelled)
```

---

## 4. Lưu ý kỹ thuật
* **Lưu trữ trong bộ nhớ (In-memory):** Toàn bộ dữ liệu đặt phòng được lưu trữ trong từ điển (`_dict`) của tiến trình Python hiện tại. Dữ liệu sẽ mất đi khi ứng dụng khởi động lại hoặc gọi hàm `reset_store()`.
* **Xung đột lịch:** Hệ thống chỉ tính toán xung đột đối với các lịch đặt có trạng thái là `confirmed`. Các lịch đặt đã bị hủy (`cancelled`) không ảnh hưởng đến việc kiểm tra lịch trống hoặc tạo lịch mới.
