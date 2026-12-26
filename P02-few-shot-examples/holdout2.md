# Tập holdout mới

20 case, mỗi nhãn 4 case, chỉ dùng để chấm. Tập này được viết và chốt đáp án ngày 26/12/2026, trước khi chốt v3 và trước khi chạy bất kỳ prompt nào trên đó.

| Mã | Bug report | Đáp án |
|---|---|---|
| K01 | Lịch của em bị sai. | need_info |
| K02 | Email nhắc lịch gửi cho ai cũng ghi ngày theo kiểu Mỹ, ngày trong app thì đúng. | backend |
| K03 | Phòng N7 không đặt được vì giờ mở cửa đang lưu là 25:00, phòng khác bình thường. | data |
| K04 | Tên phòng dài bị đè lên nút Đặt phòng ở trang danh sách, phóng to cửa sổ thì hết. | ui |
| K05 | Em đặt phòng cho ba tháng sau thì bị báo lỗi, server hỏng à? Trang hướng dẫn ghi chỉ được đặt trước tối đa 30 ngày. | not_a_bug |
| K06 | Cứ nhập danh sách phòng từ file Excel là phòng nào trong file cũng bị lưu thành hai phòng. | backend |
| K07 | API lỗi rồi mọi người ơi. | need_info |
| K08 | Chi nhánh Vinh có hai bản ghi giống hệt nhau trong trang quản trị, chi nhánh khác chỉ có một. | data |
| K09 | Server chết hay sao mà bấm Lọc xong màn hình trắng. Xem log thì API vẫn trả đủ danh sách. | ui |
| K10 | Tụi mình trả phòng lúc 10h mà 10h45 người khác vẫn không đặt được, hệ thống treo rồi. Lịch của tụi mình tới 11h. | not_a_bug |
| K11 | Bấm Xuất báo cáo thì API trả 500, tháng nào cũng vậy. | backend |
| K12 | Vẫn chưa được đâu, hôm qua em báo rồi mà. | need_info |
| K13 | Thư gửi cho chị Hà bị trả lại, hồ sơ chị ấy đang lưu email thiếu chữ @. Người khác nhận bình thường. | data |
| K14 | Có cách nào xem lịch của cả team trong một trang không? | not_a_bug |
| K15 | Database sai giờ rồi: lịch tuần vẽ ô ở 15:00 trong khi trang chi tiết ghi 14:00. API của cả hai trang đều trả 14:00. | ui |
| K16 | Ai đổi mật khẩu xong cũng bị lưu mất ảnh đại diện. | backend |
| K17 | Phần thông báo chạy không ổn, xem giúp nhé. | need_info |
| K18 | App hơi chậm. Với lại lịch #3307 đang lưu ngày họp vào năm 2062, các lịch khác đúng năm. | data |
| K19 | Chuyển app sang tiếng Anh thì nút Lưu ở trang hồ sơ vẫn ghi tiếng Việt, các nút khác đổi đúng. | ui |
| K20 | Mất dữ liệu rồi, em không thấy cột số điện thoại khách nữa. Thông báo tuần trước ghi từ nay chỉ quản trị viên xem được cột này. | not_a_bug |
