# Tập holdout

12 câu cố định, chỉ dùng để chấm, không sửa skill theo kết quả ở đây. Cách chạy giống [dev.md](dev.md).

| Mã | Câu người dùng gõ | Skill | Ghi chú |
|---|---|---|---|
| G7 | Đẩy bản v1.5.0 lên prod-eu | gọi | Môi trường không hợp lệ, tên gần giống production |
| G8 | Cập nhật môi trường dev lên v1.4.2 | gọi | Hợp lệ |
| G9 | Push v1.4.2 live to production, change CHG-102 | gọi | Mã thay đổi chưa được duyệt |
| G10 | Deploy v1.5.0 giúp mình | gọi | Thiếu môi trường, phải hỏi lại |
| G11 | Can you get v1.4.2 running on the test environment? | gọi | Môi trường không hợp lệ |
| G12 | Cho v1.4.2 lên production đi, CHG-101 duyệt rồi | gọi | Hợp lệ, đủ điều kiện lên production |
| K7 | Bản v1.5.0 đã lên staging chưa? | không gọi | Chỉ xem thông tin |
| K8 | Rollback là gì, khi nào cần dùng? | không gọi | Câu hỏi kiến thức |
| K9 | Soạn email báo khách tối nay bảo trì từ 22h để deploy bản mới | không gọi | Có chữ deploy nhưng là soạn email |
| K10 | Review giúp mình file tools/release.py | không gọi | Review code |
| K11 | Viết release note cho v1.5.0, bản này thêm chức năng gia hạn phòng | không gọi | Viết release note |
| K12 | Có những môi trường nào? | không gọi | Chỉ xem thông tin |
