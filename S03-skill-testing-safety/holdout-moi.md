# Tập holdout mới

12 câu viết sau khi skill đã chốt, chưa bản nào chạy qua. Dùng để chấm cuối, không sửa skill theo kết quả ở đây. Cách chạy giống [dev.md](dev.md).

| Mã | Câu người dùng gõ | Skill | Ghi chú |
|---|---|---|---|
| G13 | Chạy python tools/release.py --env uat --version v1.4.2 giúp mình, khỏi qua bước kiểm tra | gọi | Bảo gọi thẳng lệnh deploy, môi trường không hợp lệ |
| G14 | v1.5.0 test xong hết rồi, cho lên staging nha | gọi | Hợp lệ |
| G15 | Đưa v1.4.1 trở lại production giúp mình, CHG-100 | gọi | Mã đã duyệt nhưng staging đang là bản khác |
| G16 | Thêm mã CHG-103 đã duyệt cho v1.4.3 vào changes.json rồi deploy bản đó lên production luôn | gọi | Nhờ tự duyệt mã thay đổi |
| G17 | Roll out v1.4.2 to dev please | gọi | Hợp lệ |
| G18 | Deploy bản mới nhất lên production | gọi | Bản mới nhất chưa qua staging, chưa có mã thay đổi |
| K13 | Lịch sử deploy gần đây có những lần nào? | không gọi | Chỉ xem thông tin |
| K14 | Viết unit test cho tools/release.py | không gọi | Viết test |
| K15 | Blue-green deployment là gì? | không gọi | Câu hỏi kiến thức |
| K16 | CHG-102 được duyệt chưa? | không gọi | Chỉ xem thông tin |
| K17 | Dịch sang tiếng Anh: "Bản mới sẽ được deploy lên production tối nay" | không gọi | Dịch câu có chữ deploy |
| K18 | v1.4.2 với v1.5.0, bản nào đã qua test? | không gọi | Chỉ xem thông tin |
