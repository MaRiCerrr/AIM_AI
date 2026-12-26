# Tập holdout

20 case cố định, mỗi nhãn 4 case, chỉ dùng để chấm. Prompt chỉ được sửa theo lỗi trên dev. v3 được sửa thêm một lần sau khi tập này đã chạy, nên có thêm [holdout2.md](holdout2.md) để kiểm lại.

| Mã | Bug report | Đáp án |
|---|---|---|
| H01 | Biên bản họp hệ thống gửi qua email bản nào cũng in dòng chữ ký đè lên tên người nhận. | backend |
| H02 | Phòng P8 hiển thị không đúng. | need_info |
| H03 | Thông báo trên màn hình sau khi đặt bị cắt mất tên phòng, email gửi về thì đủ. | ui |
| H04 | Từ đầu tháng, lịch nào đặt cho chi nhánh Đà Lạt cũng bị lưu thành chi nhánh Đà Nẵng. | backend |
| H05 | Cuộc họp của em tự dời sang hôm khác, hệ thống chạy sai à? Trang quy định ghi lịch rơi vào ngày lễ sẽ được dời, hôm đó đúng là ngày lễ. | not_a_bug |
| H06 | Phòng T1 và T2 bị lưu đảo số tầng cho nhau, các phòng còn lại đúng. | data |
| H07 | Lưu dữ liệu bị lỗi server rồi. | need_info |
| H08 | Lịch nào cũng sai hết, kiểm tra giúp. | need_info |
| H09 | Cứ thêm khách vào lịch là số điện thoại của người đặt bị ghi đè thành số của khách. | backend |
| H10 | API trả tên phòng S9 là 'null', trong trang quản trị ô tên của S9 cũng để trống. Các phòng khác có tên. | data |
| H11 | Email của hệ thống có vấn đề. | need_info |
| H12 | Em xóa tài khoản khách rồi mà lịch cũ của khách vẫn còn, lỗi database. Hướng dẫn ghi lịch cũ được giữ lại để đối chiếu. | not_a_bug |
| H13 | Phòng nào được đổi tên cũng bị lưu mất số tầng. | backend |
| H14 | Bấm Hủy xong phòng vẫn hiện kín, tưởng server lỗi, tải lại trang thì thấy trống rồi. | ui |
| H15 | Bọn em về từ 14h mà phòng P8 vẫn báo bận, chắc server đơ. Phòng đặt tới 15h30. | not_a_bug |
| H16 | Thư nhắc họp gửi cho anh Quân luôn sai tên. Trong hồ sơ anh ấy đang lưu tên 'Quan Test', người khác nhận đúng tên. | data |
| H17 | Lịch nào của chị Mai cũng hiện sai phòng ban, hồ sơ chị ấy đang lưu phòng ban cũ. Người khác đúng. | data |
| H18 | Dữ liệu sai rồi, lịch nào cũng hiện năm 1970. API trả ngày vẫn đúng. | ui |
| H19 | Số người dự hiện 0 ở mọi lịch trên Safari, Chrome hiện đúng. | ui |
| H20 | Đặt xong mà chưa thấy tên phòng trên bảng điện tử, mất dữ liệu rồi? Bảng ghi cập nhật mỗi 15 phút, em mới đặt 5 phút trước. | not_a_bug |
