# BookRoom Changelog

## 2.4.1 (2026-12-29)
- Thêm job `expiry-sweeper` chạy mỗi 10 giây, dùng chung `db_pool_max` (20 kết nối) với API chính và giữ kết nối trong lúc quét.
- Chưa bật kiểm tra `confirm_booking_require_idempotency_key` (đang để `false` để tương thích ngược).

## 2.4.0 (2026-12-20)
- Tách worker `sync_calendar` ra hàng đợi riêng.
