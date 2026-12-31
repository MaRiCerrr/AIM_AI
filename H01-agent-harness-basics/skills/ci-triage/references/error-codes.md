# Bảng mã lỗi CI mẫu (Level 3 reference)

- `KeyError`: thiếu khóa bắt buộc trong payload đặt phòng (thường là `room_id`).
- `AssertionError 200 != 500`: API trả mã lỗi máy chủ thay vì thành công.
- `TimeoutError`: dịch vụ phụ thuộc phản hồi quá ngưỡng cấu hình.
