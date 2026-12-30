# API_REVIEW.md

## Bảng tóm tắt các phát hiện

| STT | Vấn đề | Hàm / Vị trí | Mức độ nghiêm trọng | Tác động |
| :-- | :-- | :-- | :-- | :-- |
| 1 | Rò rỉ tham chiếu bộ nhớ trong (In-memory reference leak) | `create_booking`, `get_booking`, `list_bookings`, `cancel_booking` | Cao | Cho phép caller chỉnh sửa trực tiếp dữ liệu gốc trong `_bookings` mà không qua hàm, phá vỡ tính toàn vẹn dữ liệu. |
| 2 | Lỗi logic/chuyển trạng thái (Thiếu kiểm tra trạng thái trước khi hủy) | `cancel_booking` | Trung bình | Cho phép hủy một đặt phòng đã ở trạng thái `cancelled`, ghi đè `cancel_reason` không cần thiết. |
| 3 | Thiếu validate dữ liệu (`attendees`) | `create_booking` | Trung bình | Cho phép truyền số lượng người tham gia (`attendees`) âm hoặc bằng 0, không logic với thực tế. |
| 4 | Thiếu validate dữ liệu (`room_id`) trong `check_availability` | `check_availability` | Thấp | Cho phép kiểm tra trạng thái cho mã phòng không tồn tại thay vì trả về lỗi 400. |

---

## Chi tiết từng phát hiện

### 1. Rò rỉ tham chiếu bộ nhớ trong (In-memory reference leak)
* **Bằng chứng:** 
  - Lưu trữ trực tiếp dictionary `booking` vào store: `_bookings[booking_id] = booking` trong hàm `create_booking`.
  - Trả về trực tiếp tham chiếu dictionary: `return 200, booking` trong `get_booking`, `cancel_booking`, `create_booking` và thêm trực tiếp vào danh sách trong `list_bookings`.
* **Mức độ nghiêm trọng:** Cao
* **Tác động:** Bên ngoài (caller) có thể thay đổi trực tiếp nội dung của booking (ví dụ: `booking['status'] = 'confirmed'`) mà không thông qua các hàm nghiệp vụ, dẫn đến lệch lạc dữ liệu trong hệ thống.
* **Đề xuất sửa:** Sử dụng `copy.deepcopy()` hoặc trả về bản sao dictionary khi lưu trữ và trả dữ liệu về cho client.
  ```python
  import copy
  # Trong create_booking, get_booking, v.v.
  return 200, copy.deepcopy(booking)
  ```

---

### 2. Thiếu kiểm tra trạng thái trước khi hủy (Logic chuyển trạng thái)
* **Bằng chứng:** Hàm `cancel_booking` thực hiện gán đè trạng thái trực tiếp mà không kiểm tra trạng thái hiện tại:
  ```python
  def cancel_booking(booking_id, reason=""):
      booking = _bookings.get(booking_id)
      if booking is None:
          return 404, {"error": f"Không tìm thấy đặt phòng {booking_id}"}
      booking["status"] = "cancelled" # Không kiểm tra booking["status"] == "cancelled" trước đó
      booking["cancel_reason"] = reason
      return 200, booking
  ```
* **Mức độ nghiêm trọng:** Trung bình
* **Tác động:** Cho phép "hủy lại" một lịch đặt phòng đã bị hủy trước đó, có thể làm mất đi lý do hủy cũ (`cancel_reason`) nếu lý do mới truyền vào là chuỗi rỗng (`""`).
* **Đề xuất sửa:** Thêm điều kiện kiểm tra trạng thái hiện tại của booking trước khi thực hiện hủy:
  ```python
  if booking["status"] == "cancelled":
      return 400, {"error": f"Đặt phòng {booking_id} đã bị hủy trước đó"}
  ```

---

### 3. Thiếu validate dữ liệu cho trường `attendees`
* **Bằng chứng:** Trong hàm `create_booking`, tham số `attendees` được nhận vào và lưu thẳng vào dictionary mà không có bất kỳ câu lệnh kiểm tra hợp lệ nào:
  ```python
  def create_booking(room_id, organizer, start_hour, end_hour, title, attendees=1):
      # Không có validate attendees > 0 hoặc là kiểu số nguyên (int)
  ```
* **Mức độ nghiêm trọng:** Trung bình
* **Tác động:** Người dùng có thể truyền vào giá trị âm (`attendees=-5`) hoặc kiểu dữ liệu không phù hợp, gây sai lệch thông tin thống kê hoặc logic nghiệp vụ sau này.
* **Đề xuất sửa:** Bổ sung validate cho `attendees` tại `create_booking`:
  ```python
  if not isinstance(attendees, int) or attendees <= 0:
      return 400, {"error": "Số lượng người tham gia phải là số nguyên lớn hơn 0"}
  ```

---

### 4. Thiếu validate dữ liệu `room_id` trong hàm `check_availability`
* **Bằng chứng:** Hàm `check_availability` chỉ kiểm tra giờ mà bỏ qua kiểm tra `room_id` có nằm trong danh sách hợp lệ hay không:
  ```python
  def check_availability(room_id, start_hour, end_hour):
      if not isinstance(start_hour, int) or not isinstance(end_hour, int) or start_hour >= end_hour:
          return 400, {"error": "Khung giờ không hợp lệ"}
      # Thiếu: if room_id not in VALID_ROOMS: return 400, ...
  ```
* **Mức độ nghiêm trọng:** Thấp
* **Tác động:** Không nhất quán với hàm `create_booking` (hàm `create_booking` có kiểm tra `VALID_ROOMS`), cho phép kiểm tra lịch trống cho một mã phòng không tồn tại.
* **Đề xuất sửa:** Bổ sung kiểm tra `room_id` ở đầu hàm `check_availability`:
  ```python
  if room_id not in VALID_ROOMS:
      return 400, {"error": f"Phòng không hợp lệ: {room_id}"}
  ```
