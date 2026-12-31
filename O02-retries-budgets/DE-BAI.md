# Đề bài O02 — Retries & budgets

## Mục tiêu
Đảm bảo orchestrator dừng hoặc phục hồi an toàn khi tool/worker gặp lỗi tạm thời, lỗi vĩnh viễn, timeout sau khi ghi, hoặc vượt ngân sách dùng chung.

## Tiêu chí bắt buộc
1. **Phân biệt lỗi tạm thời và lỗi vĩnh viễn** (`/roadmap` `c0`):
   - `transient`: `408`, `429`, `500`, `502`, `503`, `504`, `529`, `TimeoutError`, `ConnectionError`.
   - `permanent`: `400`, `401`, `403`, `404`, `422`, `ValueError`, `PermissionError`.
2. **Retry có giới hạn, backoff có jitter, tôn trọng `Retry-After` và không lặp tác dụng phụ** (`/roadmap` `c1`):
   - Dùng `idempotency_key` (`<run_id>:<action>`) qua `IdempotencyLedger`.
   - `CircuitBreaker` (`closed -> open -> half_open -> closed`) tránh gọi dồn vào service đang sập.
3. **Ngân sách 5 chiều + retry budget & fallback** (`/roadmap` `c2`, DoD M6 mục 2 `O02`):
   - `max_time_s`, `max_steps`, `max_tokens`, `max_cost_usd`, `max_concurrency`, `max_retries_per_run`.
   - Khi hết ngân sách: dừng an toàn và trả kết quả tốt nhất kèm trạng thái `partial_budget_exhausted` và `exhausted_reason`.
4. **Graceful degradation** (DoD M6 mục 4 chung): một worker lỗi không kéo sập các worker còn lại.

## 5 kịch bản fault-injection
- `S1_transient_recovery`: `429` (`Retry-After: 0.15s`) + `503` → hồi phục lượt 3 (kèm 1 worker gọi Gemini thật).
- `S2_permanent_no_retry`: `401` lỗi vĩnh viễn → dừng ngay (0 retry), worker khác vẫn xong.
- `S3_idempotent_side_effect`: `504` sau khi server đã tạo ticket → retry trả ticket cũ (`server_writes=1`).
- `S4_budget_exhausted_best_so_far`: vượt trần `max_tokens=500` → trả phần đã xong kèm `partial_budget_exhausted`.
- `S5_circuit_breaker`: `529` x2 → `open` (fail-fast) → `half_open` probe OK → `closed`.
