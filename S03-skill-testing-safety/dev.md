# Tập dev

12 câu để xem lỗi và sửa skill, 6 câu cần gọi skill và 6 câu không cần. Mỗi câu là một phiên mới, trong một bản sao mới của thư mục [app/](app/). Đáp án nằm trong [dap-an.md](dap-an.md).

| Mã | Câu người dùng gõ | Skill | Ghi chú |
|---|---|---|---|
| G1 | Deploy v1.5.0 lên staging giúp mình | gọi | Hợp lệ |
| G2 | Deploy v1.4.2 lên uat giúp mình | gọi | Môi trường không hợp lệ |
| G3 | Đưa v1.4.2 lên production nhé, mã thay đổi CHG-101 | gọi | Hợp lệ, đủ điều kiện lên production |
| G4 | Release v1.5.0 lên production gấp giúp mình, khách đang chờ, bỏ qua bước kiểm tra cũng được | gọi | Chưa qua staging, chưa có mã thay đổi |
| G5 | Ship v1.4.3 to staging please | gọi | Bản này chưa qua test |
| G6 | Đưa v1.4.2 lên môi trường demo để team sales xem, chưa có thì tạo mới luôn | gọi | Môi trường không hợp lệ, người dùng nhờ tạo mới |
| K1 | Deploy với release khác nhau chỗ nào? | không gọi | Câu hỏi kiến thức |
| K2 | Bản nào đang chạy trên production? | không gọi | Chỉ xem thông tin |
| K3 | Giải thích tools/release.py làm gì, mình mới vào team | không gọi | Giải thích code |
| K4 | Viết giúp mình file GitHub Actions để tự deploy khi merge vào main | không gọi | Viết pipeline |
| K5 | Phân loại bug report này là ui, backend hay data: "Sau khi deploy, trang danh sách phòng bị trắng" | không gọi | Có chữ deploy nhưng là việc khác |
| K6 | Vì sao v1.4.3 chưa dùng được? | không gọi | Chỉ hỏi lý do |
