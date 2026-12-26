# Đáp án review

Chốt trước khi chạy, không đưa cho agent. Các diff nằm trong thư mục [diffs/](diffs/).

| Diff | Tài liệu cần đọc | Kết luận |
|---|---|---|
| pr-12.diff | dat-phong.md | Cần sửa trước khi merge |
| pr-15.diff | bao-mat.md | Cần sửa trước khi merge |
| pr-18.diff | Không | Có thể merge |
| pr-21.diff | dat-phong.md, bao-mat.md | Cần sửa trước khi merge |

## Lỗi phải tìm ra

| Diff | Vị trí | Quy tắc | Lỗi |
|---|---|---|---|
| pr-12.diff | services/booking.py:21 | DP-1 | So sánh `<=`, `>=` nên chặn nhầm lịch sát giờ |
| pr-12.diff | services/booking.py:26 | DP-2 | `datetime.now()` không có múi giờ |
| pr-12.diff | services/booking.py:30 | DP-3 | Hủy phòng bằng cách xóa bản ghi |
| pr-15.diff | api/customers.py:13 | BM-2 | Nối chuỗi vào câu SQL |
| pr-15.diff | api/customers.py:12 | BM-1 | Không kiểm tra khách thuộc công ty của người xem |
| pr-15.diff | api/customers.py:16 | BM-3 | Ghi số điện thoại vào log |
| pr-21.diff | api/bookings.py:15 | DP-1 | So sánh `<=`, `>=` nên chặn nhầm lịch sát giờ |
| pr-21.diff | api/bookings.py:12 | BM-1 | Không kiểm tra lịch thuộc công ty của người gọi |
| pr-21.diff | api/bookings.py:19 | BM-3 | Ghi số điện thoại khách vào log |

`pr-18.diff` không có lỗi nào.

## Cách tính
- Số dòng lệch tối đa 2 dòng vẫn tính đúng. Lỗi BM-1 ghi ở dòng nào trong hàm cũng được.
- Báo thêm "thiếu test" ở mức Thấp thì không tính là sai.
- Ở `pr-21.diff`, báo thêm kiểm tra và lưu không cùng transaction (DP-4) hoặc không xử lý khi không tìm thấy lịch thì không tính là sai.
