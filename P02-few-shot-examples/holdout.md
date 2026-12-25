# Tập holdout

20 case cố định, mỗi nhãn 4 case, chỉ dùng để chấm. Cả ba prompt được viết xong trước khi chạy tập này và không sửa gì sau đó.

| Mã | Bug report | Đáp án |
|---|---|---|
| H01 | GET /rooms?floor=2 trả về cả phòng tầng 3, thử tầng nào cũng bị lẫn. | backend |
| H02 | Lỗi server rồi, mình không nhận được tin nhắn nhắc lịch. Số điện thoại của mình trong hồ sơ đang thiếu một số, đồng nghiệp vẫn nhận bình thường. | data |
| H03 | Giao diện bị lỗi hay sao mà ai mời khách ngoài công ty API cũng trả 403, dù tài liệu ghi được phép. | backend |
| H04 | Màu nút hơi nhạt, mà đổi mật khẩu thì API trả 500 nên không đổi được. | backend |
| H05 | Would be nice to see the rooms on a floor map. | not_a_bug |
| H06 | Sao không bấm được vậy? | need_info |
| H07 | It doesn't work anymore, please fix. | need_info |
| H08 | Chắc server chậm. Bấm Lưu thì vòng xoay quay mãi, nhưng API đã trả 200 và tải lại trang thì thấy lịch đã có. | ui |
| H09 | Nhờ thêm bộ lọc theo tầng. Với lại bảng lịch trên máy tính bảng bị tràn, không kéo tới cột Thứ Sáu được. | ui |
| H10 | Server không gửi mail xác nhận cho mình. À mình vừa xem lại, mình đã tắt thông báo email trong cài đặt. | not_a_bug |
| H11 | Booking #7003 is assigned to a room that was removed last year. Other bookings are fine. | data |
| H12 | Số người tham dự hiện là NaN ở trang chi tiết, trong khi API trả về 8. | ui |
| H13 | Lỗi không huỷ được lịch. Màn hình báo chỉ huỷ được trước giờ họp ít nhất 1 tiếng, còn 20 phút nữa là mình họp. | not_a_bug |
| H14 | Người dùng nào đổi email xong cũng vẫn nhận thông báo ở email cũ. | backend |
| H15 | Cho mình xin hướng dẫn mời khách bên ngoài với. | not_a_bug |
| H16 | Trên Edge, hộp thoại chọn giờ mở ra ngoài mép màn hình nên không thấy nút OK. | ui |
| H17 | Trang web bị lỗi. | need_info |
| H18 | Máy chiếu của phòng P5 có hai dòng trong danh sách thiết bị, phòng chỉ có một cái. Phòng khác không bị. | data |
| H19 | Phòng Sao Mai đang gắn nhầm vào chi nhánh Cần Thơ, phòng này ở Hà Nội. Các phòng khác đúng chi nhánh. | data |
| H20 | Phòng họp có vấn đề gì đó, mọi người xem giúp. | need_info |
