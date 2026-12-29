# Runbook · booking-api

## Xử lý HTTP 503 do `db_pool exhausted`
1. Kiểm tra `du-lieu/logs/booking-api.log` tìm dòng `db_pool exhausted`.
2. Đối chiếu `database.pool_max` và `database.pool_timeout_ms` trong `du-lieu/repo/config.yaml`.
3. Tạm tăng `pool_max` từ `20` lên `40` và theo dõi `slow_query`.
4. Kiểm tra chỉ số `circuit_breaker=OPEN` trước khi đóng sự cố.
