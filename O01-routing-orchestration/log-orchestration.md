# Log chạy thật O01 — Simple Routing vs Orchestrator-Workers

- Giới hạn cứng orchestrator: `MAX_WORKERS=3`, `MAX_CONCURRENCY=2`, `WORKER_TIMEOUT_S=60s`, `WORKER_MAX_STEPS=3`
- Cấm đệ quy: `orchestrator` không nằm trong `ALLOWED_SUBSYSTEMS`.

## 1. Bảng so sánh tổng hợp (4 sự cố)

| Sự cố | Loại | Pattern | Subsystems đã kiểm | Worker | Recall sub | Recall ev | KW hit | Grounding | Tokens | Thời gian (s) | Đạt |
|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| `INC-01` | `single_subsystem` | `routing` | `auth` | 1 | 1.00 | 1.00 | 0.75 | OK | 1227 | 15.23 | PASS |
| `INC-01` | `single_subsystem` | `orchestrator` | `auth` | 1 | 1.00 | 1.00 | 0.50 | OK | 1789 | 7.36 | PASS |
| `INC-02` | `single_subsystem` | `routing` | `payments` | 1 | 1.00 | 0.50 | 0.75 | OK | 1226 | 13.17 | PASS |
| `INC-02` | `single_subsystem` | `orchestrator` | `payments` | 1 | 1.00 | 0.50 | 0.75 | OK | 1907 | 9.45 | PASS |
| `INC-03` | `multi_subsystem` | `routing` | `payments` | 1 | 0.33 | 0.25 | 0.40 | OK | 1194 | 11.75 | FAIL |
| `INC-03` | `multi_subsystem` | `orchestrator` | `database, gateway, payments` | 3 | 1.00 | 1.00 | 0.80 | OK | 5318 | 23.45 | PASS |
| `INC-04` | `ambiguous_cross_subsystem` | `routing` | `gateway` | 1 | 0.00 | 0.00 | 0.00 | OK | 1284 | 14.84 | FAIL |
| `INC-04` | `ambiguous_cross_subsystem` | `orchestrator` | `auth, database, gateway` | 3 | 0.67 | 0.25 | 0.50 | OK | 5108 | 24.80 | FAIL |

- **Simple Routing:** đạt `2/4` sự cố, tổng `4931` token.
- **Orchestrator-Workers:** đạt `3/4` sự cố, tổng `14122` token (`2.86x` so với routing).

## 2. Log chi tiết một lần chia việc cho nhiều worker

### INC-03 — Checkout quay vòng rồi báo 504, đơn kẹt pending hàng loạt
- **Mode:** `orchestrate` | **Peak concurrency:** `2` (trần `2`) | **Workers:** `3/3`
- **Lý do điều phối:** Sự cố lan rộng trên nhiều hệ thống con: checkout bị 504 (gateway), đơn kẹt pending (payments & database), và đăng nhập chậm (auth). Cần điều tra đồng thời để tìm nguyên nhân gốc rễ.

**Kết quả từng worker:**
- `w1-gateway` (`gateway`, status=`ok`, severity=`critical`, tokens=`1018`, latency=`6.03s`): Gateway ghi nhận tỷ lệ lỗi HTTP 504 đạt 18.6% và độ trễ p95 tăng lên 10020ms do upstream timeout sau 10s khi gọi POST /api/payments/checkout. Circuit breaker đã chuyển sang trạng thái half-open sau 40 lần liên tiếp nhận phản hồi 504.
  - `[GW-02]` Gateway trả HTTP 504 do upstream timeout sau 10 giây khi gọi POST /api/payments/checkout lúc 09:11:42 UTC.
  - `[GW-03]` Circuit breaker cho upstream=payments chuyển sang half-open sau 40 phản hồi 504 liên tiếp.
- `w2-payments` (`payments`, status=`ok`, severity=`critical`, tokens=`968`, latency=`10.73s`): Hệ thống thanh toán gặp lỗi timeout checkout do cạn kiệt kết nối database (pool 50/50), khiến 412 đơn hàng bị kẹt trạng thái pending và p95 latency tăng lên 9400ms.
  - `[PAY-03]` Checkout commit timeout sau 8000ms do cạn kiệt pool kết nối database (50/50) trên db-primary, để lại đơn hàng ở trạng thái pending.
  - `[PAY-04]` Worker queue billing-capture có backlog tăng vọt lên 412 jobs do db-primary bị chờ khóa trên bảng ledger_entries.
- `w3-database` (`database`, status=`ok`, severity=`critical`, tokens=`1017`, latency=`4.17s`): Database bị cạn kiệt connection pool (50/50) và quá tải CPU (94.5%) do migration tạo index không dùng lệnh CONCURRENTLY trên bảng ledger_entries, gây ra exclusive lock và 31 session chờ khóa.
  - `[DB-03]` Connection pool đã bị cạn kiệt hoàn toàn ở mức 50/50 active connections khiến các yêu cầu kết nối mới bị từ chối hoặc xếp hàng.
  - `[DB-02]` Có 31 session đang chờ khóa do lệnh migration giữ exclusive SHARE lock trên bảng ledger_entries.
  - `[DB-01]` CPU của database tăng cao đạt mức 94.5% và có 31 phiên làm việc đang chờ khóa (lock_wait_sessions).

**Tổng hợp nguyên nhân gốc:** Nguyên nhân gốc rễ là do migration tạo index trên bảng ledger_entries mà không dùng lệnh CONCURRENTLY, gây ra exclusive SHARE lock và giữ 31 session chờ khóa trên database. Điều này làm cạn kiệt connection pool (50/50), đẩy CPU lên 94.5% và khiến các giao dịch thanh toán bị timeout, dẫn đến hàng loạt đơn hàng kẹt ở trạng thái pending và gateway trả lỗi HTTP 504.
- **Hệ thống bị ảnh hưởng:** `gateway, payments, database`
- **Subtask lỗi:** `[]`
- **Kiểm tra truy vết (grounding):** `ok=True`, `claims=7`, `bad=0`

### INC-04 — Khách hàng doanh nghiệp báo hệ thống chập chờn sau deploy sáng nay
- **Mode:** `orchestrate` | **Peak concurrency:** `2` (trần `2`) | **Workers:** `3/3`
- **Lý do điều phối:** Sự cố xảy ra toàn bộ hệ thống ngay sau bản deploy sáng nay nhưng chưa rõ nguồn gốc dịch vụ, cần phối hợp kiểm tra đồng thời nhiều hệ thống con (gateway, auth, payments, database) để xác định nguyên nhân gốc rễ.

**Kết quả từng worker:**
- `w1-gateway` (`gateway`, status=`ok`, severity=`critical`, tokens=`945`, latency=`4.69s`): Gateway ghi nhận tỷ lệ lỗi HTTP 504 đạt 18.6% và độ trễ p95 lên tới 10020ms do timeout upstream khi gọi dịch vụ thanh toán. Circuit breaker cho dịch vụ payments đã chuyển sang trạng thái half-open.
  - `[GW-03]` Circuit breaker chuyển sang trạng thái half-open sau 40 phản hồi 504 liên tiếp từ upstream payments.
- `w2-auth` (`auth`, status=`ok`, severity=`degraded`, tokens=`1093`, latency=`18.12s`): Hệ thống auth ghi nhận tỷ lệ lỗi 14.2% và latency tăng lên 480ms sau bản deploy v2.14.0. Nguyên nhân chính do lỗi xác thực SSO callback (sai certificate thumbprint) và nghẽn kết nối DB upstream.
  - `[AUTH-01]` Tỷ lệ lỗi đạt 14.2% với p95 latency là 480ms sau khi deploy v2.14.0 lúc 08:56 UTC.
  - `[AUTH-02]` Lỗi xác thực SSO callback do sai certificate thumbprint (expected 9A:4F, got 7C:12) dẫn đến trả về HTTP 401.
  - `[AUTH-03]` Ghi nhận 184 lượt đăng nhập thất bại mỗi phút đối với tenant corp-saml.
  - `[AUTH-04]` P95 session validation tăng lên 480ms do kết nối upstream tới db-primary chậm.
- `w3-database` (`database`, status=`ok`, severity=`critical`, tokens=`949`, latency=`8.97s`): Database gặp sự cố quá tải do migration tạo index không dùng lệnh CONCURRENTLY gây khóa bảng, làm cạn kiệt connection pool và treo các giao dịch ghi.
  - `[DB-03]` CPU database đạt 94.5% và connection pool bị cạn kiệt hoàn toàn ở mức 50/50 kết nối.

**Tổng hợp nguyên nhân gốc:** Hệ thống chập chờn do bản deploy sáng nay gây lỗi xác thực SSO callback (sai certificate thumbprint ở auth) kết hợp với quá tải database do migration tạo index khóa bảng, dẫn đến timeout upstream và cạn kiệt connection pool tại gateway.
- **Hệ thống bị ảnh hưởng:** `gateway, auth, database`
- **Subtask lỗi:** `[]`
- **Kiểm tra truy vết (grounding):** `ok=True`, `claims=6`, `bad=0`
