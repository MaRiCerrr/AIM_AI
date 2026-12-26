# Quy tắc đặt phòng

| Mã | Quy tắc | Vì sao |
|---|---|---|
| DP-1 | Hai lịch trùng nhau khi `start < other.end` và `end > other.start`. Lịch kết thúc 10:00 và lịch bắt đầu 10:00 không trùng | Dùng `<=` hoặc `>=` sẽ chặn nhầm hai cuộc họp sát giờ |
| DP-2 | Thời gian lưu theo UTC, dùng `datetime.now(timezone.utc)`. Không dùng `datetime.now()` hay `datetime.utcnow()` | Chi nhánh ở nhiều múi giờ, thời gian không có múi giờ sẽ lệch |
| DP-3 | Hủy phòng là đổi `status` thành `cancelled`, không xóa bản ghi | Báo cáo sử dụng phòng cần lịch sử hủy |
| DP-4 | Kiểm tra trùng lịch và lưu lịch nằm trong cùng một transaction | Hai người đặt cùng lúc có thể cùng qua bước kiểm tra |
