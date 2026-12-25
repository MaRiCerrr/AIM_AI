# Tập dev

40 case để xem lỗi và sửa prompt.

| Mã | Bug report | Đáp án |
|---|---|---|
| D01 | Thông báo đẩy nào gửi tới điện thoại cũng in giờ họp dính liền với tên phòng, chữ khó đọc. | backend |
| D02 | Từ bản cập nhật hôm qua, lịch nào tạo mới cũng bị lưu thiếu tên người đặt. Lịch cũ vẫn đủ. | backend |
| D03 | Server lỗi hay sao mà phòng D4 hiện ảnh của phòng khác. Trong trang quản trị, link ảnh của D4 đang trỏ sang ảnh phòng E1. | data |
| D04 | Backend bị sai rồi, mình là nhân viên mà không xem được báo cáo chi phí. Trang ghi báo cáo này chỉ dành cho quản lý. | not_a_bug |
| D05 | Phòng F2 không cho đặt vì hệ thống ghi đang bảo trì, thật ra sửa xong từ tháng trước rồi. Nhờ sửa lỗi server giúp. | data |
| D06 | Tin nhắn xác nhận nào cũng viết hoa toàn bộ tên phòng, thông tin vẫn đúng. | backend |
| D07 | Dữ liệu sai hàng loạt: cứ gia hạn cuộc họp là tên người chủ trì bị xóa trắng. | backend |
| D08 | Tiện thể cho thêm phần chấm sao nhé. Nút Gửi trên iPad bị bàn phím che nên không gửi được góp ý. | ui |
| D09 | Thư mời của riêng lịch #5521 ghi sai tên phòng, trong lịch đó cũng đang lưu tên sai. Thư của các lịch khác đúng. | data |
| D10 | Email xác nhận mở trong hộp thư thì đúng, xem lại chính email đó trên trang web thì chữ tràn ra ngoài khung. | ui |
| D11 | Nhân viên nào chuyển phòng ban xong cũng bị lưu thành hai hồ sơ. | backend |
| D12 | Đặt phòng lỗi hoài. | need_info |
| D13 | Từ thứ Hai, tài khoản mới nào cũng bị lưu phòng ban thành 'Chưa rõ' dù lúc đăng ký đã chọn. | backend |
| D14 | Sau khi chuyển dữ liệu từ hệ thống cũ, 14 phòng ở chi nhánh Huế bị mất số tầng. Phòng tạo mới trên hệ thống này thì có đủ. | data |
| D15 | Không đặt được phòng. | need_info |
| D16 | Màn hình báo 'Đã lưu' nhưng lịch không được tạo. API trả 400 vì thiếu tiêu đề, giao diện không hiện lỗi đó. | ui |
| D17 | Dữ liệu của em biến mất: lịch tháng trước không còn. Trang giới thiệu ghi lịch cũ chỉ giữ 30 ngày. | not_a_bug |
| D18 | Ai đặt phòng qua điện thoại thì ghi chú trong lịch cũng bị lưu thành ký tự lạ. | backend |
| D19 | Cột Giờ bắt đầu hiện 'Invalid Date' trên Firefox, Chrome vẫn hiện 09:00 cho cùng lịch đó. | ui |
| D20 | Cứ sửa giờ họp là hệ thống lưu thêm một lịch nữa, thành ra danh sách đầy lịch trùng. | backend |
| D21 | Trang tải hơi chậm, và phòng C3 không đặt được vì hệ thống đang ghi sức chứa 0 người, các phòng khác vẫn đặt bình thường. | data |
| D22 | Họp xong 30 phút mà phòng vẫn báo bận, chắc server treo. Lịch đó mình đặt tới 17h nhưng họp xong sớm. | not_a_bug |
| D23 | Sáng nay vào thấy lạ lạ, mọi người kiểm tra lại nhé. | need_info |
| D24 | Em họp ở phòng M3 xong sớm cả tiếng mà người khác vẫn không đặt vào được, server treo à? Lịch của em đặt tới 16h. | not_a_bug |
| D25 | Chắc database hỏng rồi, giờ họp hiện lệch 1 tiếng. API trả 09:00 mà màn hình hiện 10:00. | ui |
| D26 | Bấm vào ô ngày thì lịch chọn ngày không bung ra, phải gõ tay. Gõ tay thì vẫn đặt được bình thường. | ui |
| D27 | Lỗi hàng loạt hay sao ấy: tài khoản Minh và Thảo bị lưu nhầm múi giờ, những người còn lại đều đúng. | data |
| D28 | Nên thêm dark mode. À mà nút Đặt phòng trên điện thoại bị thanh menu che, bấm không được. | ui |
| D29 | Chắc phần email hỏng rồi, server lỗi đó. | need_info |
| D30 | Booking #8812 has an end time earlier than its start time. All other bookings look fine. | data |
| D31 | Lịch nào đổi phòng xong thì phòng cũ vẫn bị giữ, không ai đặt lại được. | backend |
| D32 | Đặt phòng 20 người báo lỗi 'vượt quá sức chứa', phòng này chỉ có 12 chỗ. Lỗi này sửa giúp mình. | not_a_bug |
| D33 | App lỗi rồi, sửa gấp giúp mình. | need_info |
| D34 | Lịch #9120 không có tên người đặt, các lịch khác tạo cùng ngày vẫn có đủ. | data |
| D35 | The calendar is broken again!! | need_info |
| D36 | Em đặt cả buổi sáng, từ 9h không còn ai dùng mà phòng vẫn báo kín, lỗi server hả? Lịch em đặt đến 12h. | not_a_bug |
| D37 | Trong danh sách nhân viên, chị Lan có hai bản ghi trùng email, một cái ghi phòng Kế toán, một cái ghi phòng Nhân sự. | data |
| D38 | Tên mình trong hồ sơ ghi sai dấu. Ngoài ra bấm Đăng nhập toàn bị 503, thử lại mấy lần mới vào được. | backend |
| D39 | Vé mời dạng PDF hệ thống gửi đi cái nào cũng in nhầm logo công ty cũ. | backend |
| D40 | Database mất lịch của mình rồi! Lọc theo Tuần thì không thấy, chuyển sang Tháng lại thấy, API của cả hai đều trả về lịch đó. | ui |
