---
doc_id: incident-escalation
title: Xử lý sự cố thường gặp và kênh hỗ trợ
category: operations
audience: all-devs
version: 1.0
updated_at: 2026-12-18
owner: team-sre
---

# Xử lý sự cố thường gặp và kênh hỗ trợ

## Các mã lỗi API thường gặp khi dev và test

- `401 Unauthorized`: session hoặc token đăng nhập đã hết hạn; cần đăng nhập lại hoặc kiểm tra `AUTH_SECRET` trong `.env.local` có bị thay đổi giữa hai lần khởi động hay không.
- `409 Conflict`: khung giờ đặt phòng bị chồng lấn với một booking hiện có ở trạng thái `CONFIRMED` hoặc `PENDING_APPROVAL`. Kiểm tra lại múi giờ `Asia/Ho_Chi_Minh` khi gửi timestamp ISO.
- `500 Internal Server Error` kèm `P1001`: Prisma không kết nối được PostgreSQL. Kiểm tra service PostgreSQL đã bật và giá trị `DATABASE_URL` trong `.env.local`.

## Kênh hỗ trợ và nguyên tắc an toàn production

Thành viên mới gặp vướng mắc kỹ thuật hãy hỏi trước ở kênh `#bookroom-dev` (ưu tiên kèm log lỗi và lệnh đã chạy, đã che secret). Sự cố ảnh hưởng môi trường production cần tag `@oncall-bookroom` tại kênh `#bookroom-incidents`. Không tự ý chạy lệnh SQL `UPDATE`/`DELETE` trực tiếp trên database production khi chưa có sự đồng ý của SRE on-call.
