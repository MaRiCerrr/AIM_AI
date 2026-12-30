### 1. Bảng tóm tắt đánh giá mã nguồn (Code Review Summary)

| STT | Loại vấn đề | Vị trí (Hàm/Dòng) | Mức độ | Mô tả ngắn gọn |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Lỗi logic / Validate | `check_availability` | Trung bình | Thiếu kiểm tra giới hạn giờ `8..20` giống `create_booking`. |
| 2 | Lỗi chuyển trạng thái | `cancel_booking` | Thấp | Không kiểm tra trạng thái hiện tại, cho phép hủy lại lịch đã hủy. |
| 3 | Rò rỉ tham chiếu | `get_booking`, `create_booking`, v.v. | Cao | Trả về trực tiếp tham chiếu từ điển gốc trong `_bookings`, cho phép sửa đổi dữ liệu ngầm. |
| 4 | Thiếu validate dữ liệu | `create_booking` | Trung bình | Thiếu kiểm tra kiểu dữ liệu và giá trị hợp lệ cho `attendees`. |
| 5 | Điểm chưa nhất quán | `_has_conflict` & `create_booking` | Trung bình | Logic kiểm tra xung đột thời gian bị chồng lấp biên (overlap). |

---

### 2. Chi tiết từng phát hiện (Detailed Findings)

#### 1. Thiếu kiểm tra giới hạn giờ trong `check_availability`
* **Mô tả:** Hàm `create_booking` có kiểm tra khung giờ hợp lệ là trong khoảng `8..20`, nhưng hàm `check_availability` lại hoàn toàn bỏ qua bước kiểm tra này.
* **Bằng chứng mã nguồn:**
  ```python
  def check_availability(room_id, start_hour, end_hour):
      if not isinstance(start_hour, int) or not isinstance(end_hour, int) or start_hour >= end_hour:
          return 400, {"error": "Khung giờ không hợp lệ"}
      # Thiếu: if start_hour < 8 or end_hour > 20: ...
  ```
* **Tác động:** Người dùng có thể kiểm tra khung giờ ngoài giờ hành chính (ví dụ: `22..23`), trong khi hệ thống không bao giờ cho phép đặt phòng vào khung giờ đó.

---

#### 2. Lỗi chuyển trạng thái (Idempotency / State Transition)
* **Mô tả:** Hàm `cancel_booking` không kiểm tra trạng thái hiện tại của lịch đặt phòng trước khi tiến hành cập nhật.
* **Bằng chứng mã nguồn:**
  ```python
  def cancel_booking(booking_id, reason=""):
      booking = _bookings.get(booking_id)
      if booking is None:
          return 404, {"error": f"Không tìm thấy đặt phòng {booking_id}"}
      booking["status"] = "cancelled" # Ghi đè trực tiếp không quan tâm trạng thái cũ
      booking["cancel_reason"] = reason
      return 200, booking
  ```
* **Tác động:** Nếu một lịch đã bị hủy (`cancelled`) hoặc đã hoàn thành, người dùng vẫn có thể gọi `cancel_booking` lần nữa và ghi đè lý do hủy (`cancel_reason`) mà không gặp lỗi phản hồi nào.

---

#### 3. Rò rỉ tham chiếu bộ nhớ trong (Memory Reference Leak)
* **Mô tả:** Các hàm `create_booking`, `get_booking`, `cancel_booking` và `list_bookings` trả về trực tiếp đối tượng từ điển (`dict`) được lưu trữ bên trong biến toàn cục `_bookings`.
* **Bằng chứng mã nguồn:**
  ```python
  def get_booking(booking_id):
      booking = _bookings.get(booking_id)
      if booking is None:
          return 404, ...
      return 200, booking # Trả thẳng tham chiếu dict gốc
  ```
* **Tác động:** Kẻ gọi hàm (caller) có thể vô tình hoặc cố ý thay đổi trực tiếp dữ liệu bên trong (`booking["status"] = "confirmed"`) mà không thông qua các hàm API nghiệp vụ, gây sai lệch dữ liệu toàn cục của ứng dụng.

---

#### 4. Thiếu validate dữ liệu tham số `attendees`
* **Mô tả:** Tham số `attendees` trong hàm `create_booking` không được kiểm tra kiểu dữ liệu hoặc giá trị miền giá trị.
* **Bằng chứng mã nguồn:**
  ```python
  def create_booking(room_id, organizer, start_hour, end_hour, title, attendees=1):
      # Không có validate cho attendees
  ```
* **Tác động:** Người dùng có thể truyền vào các giá trị vô lý như số âm (`attendees=-5`), số không (`attendees=0`), hoặc kiểu dữ liệu sai (`attendees="abc"`), làm hỏng tính toàn vẹn dữ liệu thống kê của phòng.

---

#### 5. Logic kiểm tra xung đột thời gian (Time Overlap Logic)
* **Mô tả:** Điều kiện kiểm tra xung đột tại hàm `_has_conflict` dùng toán tử `<=` và `>=`.
  ```python
  if start_hour <= booking["end_hour"] and end_hour >= booking["start_hour"]:
      return True
  ```
* **Tác động:** Nếu phòng A có lịch đặt từ `9` đến `10`, và một yêu cầu mới đặt phòng từ `10` đến `11`, biểu thức trên sẽ tính là trùng (`9 <= 10` và `10 >= 9` $\rightarrow$ `True`). Điều này khiến hai cuộc họp không thể diễn ra nối tiếp nhau sát giờ (khung giờ `10:00` bị tranh chấp thuộc về cả hai). Thông thường, thời điểm kết thúc cuộc họp trước có thể trùng với thời điểm bắt đầu cuộc họp sau (`end_hour == start_hour` là hợp lệ).
