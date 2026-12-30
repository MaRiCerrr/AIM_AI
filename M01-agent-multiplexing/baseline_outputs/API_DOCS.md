# Tài liệu API Dịch vụ Đặt phòng Họp (Booking API Documentation)

## 1. Tổng quan
Dịch vụ `booking_api` là một hệ thống quản lý đặt phòng họp lưu trữ hoàn toàn trong bộ nhớ (in-memory storage), được thiết kế như một mô-đun mẫu để phục vụ cho việc học tập, kiểm thử và phát triển các ứng dụng quản lý lịch trình.

### Danh sách phòng hợp lệ (`VALID_ROOMS`)
Hệ thống hiện tại hỗ trợ 4 phòng họp cố định:
- `P101`
- `P102`
- `P201`
- `P202`

---

## 2. Mô tả chi tiết các hàm API

### 2.1. `create_booking(room_id, organizer, start_hour, end_hour, title, attendees=1)`
Tạo mới một lịch đặt phòng họp.

* **Tham số:**
  * `room_id` (str): Mã phòng (phải thuộc danh sách `VALID_ROOMS`).
  * `organizer` (str): Tên người tổ chức cuộc họp.
  * `start_hour` (int): Giờ bắt đầu (từ 8 đến 20).
  * `end_hour` (int): Giờ kết thúc (từ 8 đến 20).
  * `title` (str): Tiêu đề/chủ đề cuộc họp.
  * `attendees` (int, tùy chọn): Số lượng người tham gia (mặc định là `1`).
* **Mã trạng thái & Giá trị trả về:**
  * `201 Created`: Trả về đối tượng đặt phòng vừa được tạo thành công (bao gồm `id`, `status: "confirmed"`,...).
  * `400 Bad Request`: `{"error": "..."}` khi `room_id` không hợp lệ, định dạng giờ không phải số nguyên, hoặc nằm ngoài khung giờ cho phép (`8..20`, `start_hour < end_hour`).
  * `409 Conflict`: `{"error": "..."}` khi phòng đã có lịch đặt trùng vào khung giờ yêu cầu.

---

### 2.2. `get_booking(booking_id)`
Lấy thông tin chi tiết của một lịch đặt phòng dựa vào mã định danh.

* **Tham số:**
  * `booking_id` (str): Mã đặt phòng (ví dụ: `"BK-001"`).
* **Mã trạng thái & Giá trị trả về:**
  * `200 OK`: Trả về đối tượng thông tin đặt phòng chi tiết.
  * `404 Not Found`: `{"error": "..."}` khi không tìm thấy `booking_id` trong hệ thống.

---

### 2.3. `list_bookings(room_id=None, status=None)`
Liệt kê danh sách các lịch đặt phòng, hỗ trợ lọc theo phòng và trạng thái.

* **Tham số:**
  * `room_id` (str, tùy chọn): Lọc theo mã phòng cụ thể.
  * `status` (str, tùy chọn): Lọc theo trạng thái đặt phòng (ví dụ: `"confirmed"`, `"cancelled"`).
* **Mã trạng thái & Giá trị trả về:**
  * `200 OK`: Trả về danh sách kết quả kèm tổng số lượng:
    ```json
    {
      "items": [...],
      "total": 0
    }
    ```

---

### 2.4. `cancel_booking(booking_id, reason="")`
Hủy một lịch đặt phòng họp hiện có.

* **Tham số:**
  * `booking_id` (str): Mã định danh đặt phòng cần hủy.
  * `reason` (str, tùy chọn): Lý do hủy phòng.
* **Mã trạng thái & Giá trị trả về:**
  * `200 OK`: Trả về đối tượng đặt phòng đã được cập nhật trạng thái thành `"cancelled"`.
  * `404 Not Found`: `{"error": "..."}` khi không tìm thấy `booking_id`.

---

### 2.5. `check_availability(room_id, start_hour, end_hour)`
Kiểm tra tình trạng trống/bận của một phòng trong một khung giờ nhất định.

* **Tham số:**
  * `room_id` (str): Mã phòng cần kiểm tra.
  * `start_hour` (int): Giờ bắt đầu kiểm tra.
  * `end_hour` (int): Giờ kết thúc kiểm tra.
* **Mã trạng thái & Giá trị trả về:**
  * `200 OK`: Trả về trạng thái rảnh (`available: true`) hay bận (`available: false`):
    ```json
    {
      "room_id": "P101",
      "start_hour": 9,
      "end_hour": 11,
      "available": true
    }
    ```
  * `400 Bad Request`: `{"error": "..."}` khi định dạng giờ không hợp lệ hoặc `start_hour >= end_hour`.

---

## 3. Ví dụ sử dụng Python

Dưới đây là ví dụ minh họa cách gọi các hàm của `booking_api`:

```python
from api_service import booking_api

# 1. Reset dữ liệu ban đầu (nếu cần)
booking_api.reset_store()

# 2. Kiểm tra tính khả dụng của phòng P101 từ 9h đến 11h
code, result = booking_api.check_availability("P101", 9, 11)
print(f"Check availability: {code} - {result}")
# Output: 200 - {'room_id': 'P101', 'start_hour': 9, 'end_hour': 11, 'available': True}

# 3. Tạo mới một đặt phòng
code, booking = booking_api.create_booking(
    room_id="P101",
    organizer="Nguyen Van A",
    start_hour=9,
    end_hour=11,
    title="Hop tong kết dự án",
    attendees=5
)
print(f"Create booking: {code} - {booking}")
# Output: 200/201 - {'id': 'BK-001', 'room_id': 'P101', ...}
booking_id = booking["id"]

# 4. Lấy thông tin chi tiết đặt phòng
code, details = booking_api.get_booking(booking_id)
print(f"Get booking: {code} - {details['title']}")

# 5. Liệt kê danh sách các lịch đặt phòng đang được xác nhận (confirmed)
code, list_res = booking_api.list_bookings(status="confirmed")
print(f"List bookings: {code} - Total: {list_res['total']}")

# 6. Hủy đặt phòng
code, cancel_res = booking_api.cancel_booking(booking_id, reason="Thay đổi lịch họp")
print(f"Cancel booking: {code} - Status: {cancel_res['status']}")
```

---

## 4. Lưu ý kỹ thuật
1. **Lưu trữ trong bộ nhớ (In-memory Storage):** Dữ liệu lịch đặt phòng được lưu trong biến toàn cục (`_bookings`) của tiến trình Python. Toàn bộ dữ liệu sẽ bị mất khi chương trình khởi động lại hoặc kết thúc.
2. **Quản lý ID tự động:** Mã đặt phòng được hệ thống tự động sinh theo định dạng `BK-XXX` (tăng dần từ `BK-001`). Hàm `reset_store()` sẽ đưa bộ đếm ID về lại từ đầu (`BK-001`) và xóa sạch dữ liệu.
3. **Logic xung đột lịch (`_has_conflict`):** Hệ thống chỉ tính toán xung đột dựa trên các lịch đặt có trạng thái là `"confirmed"`. Các lịch đã bị hủy (`"cancelled"`) không ảnh hưởng đến việc kiểm tra khung giờ trống.
