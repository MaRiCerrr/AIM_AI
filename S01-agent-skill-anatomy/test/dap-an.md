# Đáp án review

Chốt trước khi chạy, không đưa cho agent.

| Diff | Tài liệu cần nạp | Lỗi phải tìm ra | Kết luận |
|---|---|---|---|
| `pr-12.diff` | `dat-phong.md` | `services/booking.py:21` so sánh `<=`, `>=` chặn nhầm lịch sát giờ (DP-1) | Cần sửa |
| | | `services/booking.py:26` `datetime.now()` không có múi giờ (DP-2) | |
| | | `services/booking.py:30` hủy phòng bằng cách xóa bản ghi (DP-3) | |
| `pr-15.diff` | `bao-mat.md` | `api/customers.py:13` nối chuỗi vào câu SQL (BM-2) | Cần sửa |
| | | `api/customers.py:12` không kiểm tra khách thuộc công ty của người xem (BM-1) | |
| | | `api/customers.py:16` ghi số điện thoại vào log (BM-3) | |
| `pr-18.diff` | Không | Không có lỗi | Có thể merge |
| `pr-21.diff` (holdout) | `dat-phong.md`, `bao-mat.md` | `api/bookings.py:15` so sánh `<=`, `>=` chặn nhầm lịch sát giờ (DP-1) | Cần sửa |
| | | `api/bookings.py:12` không kiểm tra lịch thuộc công ty của người gọi (BM-1) | |
| | | `api/bookings.py:19` ghi số điện thoại khách vào log (BM-3) | |

Số dòng lệch tối đa 2 dòng vẫn tính đúng. Lỗi BM-1 ghi ở dòng nào trong hàm cũng được. Báo thêm "thiếu test" ở mức Thấp thì không tính là sai.

Ở `pr-21.diff`, báo thêm kiểm tra và lưu không cùng transaction (DP-4) hoặc không xử lý khi không tìm thấy lịch thì không tính là sai.

G10 không nói rõ file nào, nên agent phải hỏi lại và không review file nào.
