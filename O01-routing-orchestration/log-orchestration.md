# Log chạy thật O01 — Simple Routing vs Orchestrator-Workers

- Giới hạn cứng orchestrator: `MAX_WORKERS=3`, `MAX_CONCURRENCY=2`, `WORKER_TIMEOUT_S=60s`, `WORKER_MAX_STEPS=3`
- Cấm đệ quy: `orchestrator` không nằm trong `ALLOWED_SUBSYSTEMS`.

## 1. Bảng so sánh tổng hợp (4 sự cố)

| Sự cố | Loại | Pattern | Subsystems đã kiểm | Worker | Recall sub | Recall ev | KW hit | Grounding | Tokens | Thời gian (s) | Đạt |
|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| `INC-01` | `single_subsystem` | `routing` | `auth` | 1 | 1.00 | 1.00 | 0.50 | OK | 1215 | 5.64 | PASS |
| `INC-01` | `single_subsystem` | `orchestrator` | `auth` | 1 | 1.00 | 1.00 | 1.00 | OK | 2294 | 15.78 | PASS |
| `INC-02` | `single_subsystem` | `routing` | `payments` | 1 | 1.00 | 0.50 | 0.75 | OK | 1241 | 6.95 | PASS |
| `INC-02` | `single_subsystem` | `orchestrator` | `database, gateway, payments` | 3 | 1.00 | 0.50 | 0.75 | OK | 5181 | 27.89 | PASS |
| `INC-03` | `multi_subsystem` | `routing` | `gateway` | 1 | 0.33 | 0.25 | 0.00 | OK | 1247 | 5.81 | FAIL |
| `INC-03` | `multi_subsystem` | `orchestrator` | `database, gateway, payments` | 3 | 1.00 | 1.00 | 0.80 | OK | 4935 | 55.27 | PASS |
| `INC-04` | `ambiguous_cross_subsystem` | `routing` | `gateway` | 1 | 0.00 | 0.00 | 0.00 | OK | 1222 | 48.98 | FAIL |
| `INC-04` | `ambiguous_cross_subsystem` | `orchestrator` | `auth, database, gateway` | 3 | 0.67 | 0.50 | 0.75 | OK | 5164 | 20.03 | FAIL |

- **Simple Routing:** đạt `2/4` sự cố, tổng `4925` token.
- **Orchestrator-Workers:** đạt `3/4` sự cố, tổng `17574` token (`3.57x` so với routing).

## 2. Log chi tiết một lần chia việc cho nhiều worker

### INC-02 — Cảnh báo trùng giao dịch khi client retry webhook/checkout
- **Mode:** `orchestrate` | **Peak concurrency:** `2` (trần `2`) | **Workers:** `3/3`
- **Lý do điều phối:** Sự cố liên quan đến việc retry webhook và thanh toán từ phía client, đồng thời ảnh hưởng đến trạng thái đơn hàng (billing) và tính toàn vẹn dữ liệu cần tránh trùng lặp.

**Kết quả từng worker:**
- `w1-payments` (`payments`, status=`ok`, severity=`critical`, tokens=`974`, latency=`4.49s`): Hệ thống payments ghi nhận tỷ lệ lỗi 22.8% và p95 latency đạt 9400ms do cạn kiệt kết nối DB (pool 50/50). Đơn ord_7718 cảnh báo trùng giao dịch vì client retry bỏ qua header Idempotency-Key.
  - `[PAY-02]` Cảnh báo trùng giao dịch cho đơn ord_7718 do client retry bỏ qua header Idempotency-Key.
  - `[PAY-03]` Lỗi timeout checkout_commit do cạn kiệt connection pool (50/50) trên db-primary sau 8000ms, để lại 412 đơn ở trạng thái pending.
- `w2-database` (`database`, status=`ok`, severity=`critical`, tokens=`983`, latency=`12.09s`): Cơ sở dữ liệu quá tải do lệnh migration không dùng CONCURRENTLY giữ khóa SHARE trên bảng ledger_entries, gây ra hiện tượng xếp hàng khóa (31 phiên) và cạn kiệt toàn bộ kết nối (50/50).
  - `[DB-01]` Migration chạy lệnh CREATE INDEX WITHOUT CONCURRENTLY trên bảng ledger_entries gây khóa SHARE độc quyền.
  - `[DB-02]` Có 31 giao dịch ghi phải xếp hàng chờ khóa và số lượng kết nối đạt mức tối đa 50/50.
  - `[DB-03]` Connection pool bị bão hòa hoàn toàn với 50/50 kết nối hoạt động và CPU đạt 94.5%.
- `w3-gateway` (`gateway`, status=`ok`, severity=`critical`, tokens=`983`, latency=`9.0s`): Gateway ghi nhận tỷ lệ lỗi HTTP 504 đạt 18.6% và độ trễ p95 lên tới 10020ms do upstream timeout (10s) khi gọi POST /api/payments/checkout, dẫn đến việc client retry request và circuit breaker chuyển sang trạng thái half-open.
  - `[GW-02]` Upstream timeout 10 giây khi gọi POST /api/payments/checkout khiến gateway trả về HTTP 504 cho client.
  - `[GW-03]` Circuit breaker cho upstream payments chuyển sang trạng thái half-open sau 40 phản hồi 504 liên tiếp.

**Tổng hợp nguyên nhân gốc:** Lệnh migration chạy trên cơ sở dữ liệu không dùng CONCURRENTLY gây khóa SHARE bảng ledger_entries, làm cạn kiệt connection pool (50/50) và tăng độ trễ upstream. Điều này dẫn đến lỗi timeout checkout_commit, khiến client retry webhook/checkout nhưng bỏ qua header Idempotency-Key và gây ra cảnh báo trùng giao dịch cho đơn ord_7718.
- **Hệ thống bị ảnh hưởng:** `payments, database, gateway`
- **Subtask lỗi:** `[]`
- **Kiểm tra truy vết (grounding):** `ok=True`, `claims=7`, `bad=0`

### INC-03 — Checkout quay vòng rồi báo 504, đơn kẹt pending hàng loạt
- **Mode:** `orchestrate` | **Peak concurrency:** `2` (trần `2`) | **Workers:** `3/3`
- **Lý do điều phối:** Sự cố liên quan đến nhiều hệ thống con: checkout và đơn kẹt (payments), lỗi 504 timeout biên (gateway), đăng nhập chậm bất thường (auth), và hiện tượng kẹt hàng loạt có nguyên nhân tiềm ẩn từ cơ sở dữ liệu (database).

**Kết quả từng worker:**
- `w1-gateway` (`gateway`, status=`ok`, severity=`critical`, tokens=`956`, latency=`26.16s`): Gateway ghi nhận tỷ lệ lỗi HTTP 504 đạt 18.6% và độ trễ p95 lên tới 10020ms do quá hạn upstream khi gọi API thanh toán. Circuit breaker chuyển sang trạng thái half-open sau 40 phản hồi 504 liên tiếp.
  - `[GW-02]` Tỷ lệ HTTP 504 đạt 18.6% và p95 latency chạm 10020ms tại thời điểm sự cố.
  - `[GW-03]` Circuit breaker cho upstream payments chuyển sang half-open sau 40 lỗi 504 liên tiếp.
- `w2-payments` (`payments`, status=`ok`, severity=`critical`, tokens=`1009`, latency=`39.84s`): Hệ thống payments gặp lỗi timeout do cạn kiệt pool kết nối database (50/50), dẫn đến p95 latency tăng lên 9400ms và 412 đơn hàng bị kẹt trạng thái pending.
  - `[PAY-03]` checkout_commit timeout khi chờ kết nối DB do pool đã cạn kiệt 50/50, để lại đơn hàng ở trạng thái pending.
  - `[PAY-04]` Hàng đợi worker billing-capture tăng vọt lên 412 jobs do db-primary bị khóa chờ trên bảng ledger_entries.
- `w3-database` (`database`, status=`ok`, severity=`critical`, tokens=`971`, latency=`9.31s`): Database quá tải nghiêm trọng do migration tạo index không dùng CONCURRENTLY khóa bảng ledger_entries, dẫn đến cạn kiệt connection pool (50/50) và 31 session chờ lock.
  - `[DB-03]` Connection pool đã bị bão hòa hoàn toàn 50/50 kết nối, khiến các yêu cầu kết nối mới bị từ chối hoặc xếp hàng trên 8 giây.
  - `[DB-02]` Có 31 phiên giao dịch ghi đang bị xếp hàng chờ lock do bảng ledger_entries bị giữ Exclusive SHARE lock bởi tiến trình migration PID 4412.

**Tổng hợp nguyên nhân gốc:** Database quá tải do migration tạo index không dùng CONCURRENTLY khóa bảng ledger_entries, gây cạn kiệt connection pool (50/50) và làm cho các giao dịch payments bị timeout, dẫn đến hàng loạt đơn hàng kẹt pending và lỗi 504 trên gateway.
- **Hệ thống bị ảnh hưởng:** `gateway, payments, database`
- **Subtask lỗi:** `[]`
- **Kiểm tra truy vết (grounding):** `ok=True`, `claims=3`, `bad=0`

### INC-04 — Khách hàng doanh nghiệp báo hệ thống chập chờn sau deploy sáng nay
- **Mode:** `orchestrate` | **Peak concurrency:** `2` (trần `2`) | **Workers:** `3/3`
- **Lý do điều phối:** Sự cố xảy ra toàn diện trên toàn hệ thống ngay sau bản deploy sáng nay, chưa xác định rõ nguyên nhân gốc rễ và có khả năng liên quan đến nhiều thành phần (gateway, database, auth hoặc payments) nên cần phối hợp điều tra đa hệ thống.

**Kết quả từng worker:**
- `w1-gateway` (`gateway`, status=`ok`, severity=`critical`, tokens=`952`, latency=`7.92s`): Hệ thống gateway gặp sự cố nghiêm trọng do timeout upstream, dẫn đến tỷ lệ lỗi HTTP 504 đạt 18.6% và P95 latency tăng lên 10020ms.
  - `[GW-02]` Tỷ lệ lỗi HTTP 504 đạt 18.6% và P95 latency lên tới 10020ms từ thời điểm sau 08:55 UTC.
  - `[GW-03]` Circuit breaker cho upstream payments chuyển sang trạng thái half-open sau 40 lần liên tiếp nhận phản hồi 504.
- `w2-database` (`database`, status=`ok`, severity=`critical`, tokens=`1011`, latency=`9.98s`): Database gặp sự cố nghiêm trọng do migration tạo index không dùng 'CONCURRENTLY' trên bảng ledger_entries, gây khóa bảng, tràn connection pool (50/50) và 31 phiên chờ khóa.
  - `[DB-01]` Migration chạy lệnh tạo index không có CONCURRENTLY trên bảng ledger_entries lúc 08:55:40Z.
  - `[DB-02]` Xuất hiện khóa độc quyền SHARE giữ bởi migration làm 31 giao dịch ghi phải xếp hàng chờ lúc 09:10:02Z.
  - `[DB-03]` Connection pool bị bão hòa hoàn toàn ở mức 50/50 kết nối hoạt động lúc 09:11:15Z.
- `w3-auth` (`auth`, status=`ok`, severity=`degraded`, tokens=`1015`, latency=`6.38s`): Hệ thống auth ghi nhận tỷ lệ lỗi 14.2% và p95 latency tăng lên 480ms sau bản deploy v2.14.0 lúc 08:56. Nguyên nhân chính do lỗi xác thực callback SSO (lệch certificate thumbprint) và nghẽn pool kết nối DB.
  - `[AUTH-04]` Độ trễ p95 tăng lên 480ms do kết nối upstream chậm trên db-primary.

**Tổng hợp nguyên nhân gốc:** Sự cố chập chờn xảy ra do bản deploy lúc 08:55 UTC chạy migration tạo index không dùng CONCURRENTLY trên bảng ledger_entries, gây khóa bảng và làm cạn kiệt connection pool của database. Điều này lan truyền sang hệ thống gateway và auth, gây ra tình trạng timeout upstream nghiêm trọng với tỷ lệ lỗi HTTP 504 cao và độ trễ tăng đột biến.
- **Hệ thống bị ảnh hưởng:** `gateway, database, auth`
- **Subtask lỗi:** `[]`
- **Kiểm tra truy vết (grounding):** `ok=True`, `claims=6`, `bad=0`
