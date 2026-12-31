# O02 — Retries & budgets

Bài thực hành module **M6 · Orchestrator**: xử lý lỗi tạm thời/vĩnh viễn, retry có backoff & jitter, idempotency key, circuit breaker và ngân sách 5 chiều dùng chung.

- **Trạng thái:** Đã chạy test offline (`6/6`) và fault-injection thật (`gemini-3.5-flash-lite`), chờ push & điền form.
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Log lúc tool lỗi:** [log-retries-budgets.md](log-retries-budgets.md) | dữ liệu thô: [run-result.json](run-result.json)

## Cấu trúc thư mục
- `resilience.py`: `classify_error()`, `compute_backoff()`, `Budget` & `BudgetTracker` (5 chiều + retry budget), `CircuitBreaker`, `IdempotencyLedger`, `run_with_retry()`.
- `orchestrator_o02.py`: `run_resilient_batch()` chạy song song theo `max_concurrency`, quản lý side effect có `idempotency_key` và trả `status` (`complete` / `partial_worker_failed` / `partial_budget_exhausted`).
- `gemini.py`: gọi Gemini Interactions API **1 lượt duy nhất** (retry do `resilience.py` nắm quyền — *retry ownership* rõ ràng).
- `chay_thu.py`: chạy 5 kịch bản fault-injection (có 1 worker DB gọi Gemini thật).
- `test_o02.py`: 6 unit test offline.

## Kết quả chạy thật

| Kịch bản | Trạng thái | Workers xong / lỗi | Retries | Tokens | Cost (USD) | Kết quả |
|---|---|---|---:|---:|---:|---|
| `S1_transient_recovery` | `complete` | 2 / 0 | 2/2 | 398/4000 | 0.000075 | Tôn trọng `Retry-After=0.15s`, backoff+jitter, hồi phục lượt 3 (`max_retries_per_run=2`, ≤20% của 10 steps) |
| `S2_permanent_no_retry` | `partial_worker_failed` | 1 / 1 | 0/2 | 240/3000 | 0.000042 | `401` dừng ngay (`0` retry), `gateway` vẫn hoàn tất |
| `S3_idempotent_side_effect` | `complete` | 1 / 0 | 1/2 | 200/3000 | 0.000035 | `504` sau khi ghi → request retry chạm `server_db` lần 2, server tự dedup (`server_writes=1`, `server_dedup_hits=1`, `ticket=TKT-101`) |
| `S4_budget_exhausted_best_so_far` | `partial_budget_exhausted` | 1 / 1 | 0/2 | 600/500 | 0.000114 | Dừng tại `tokens (600 >= 500)`, giữ kết quả `['database']` |
| `S5_circuit_breaker` | `recovered` | - | - | - | - | `closed -> open` (chặn fail-fast) `-> half_open -> closed` |

> **Ghi chú trung thực về phạm vi kiểm thử:**
> - Trong `chay_thu.py`, chỉ worker `database-live` ở `S1` gọi Gemini API thật; các lỗi `429/503/401/504/529` ở `S1`–`S5` được inject xác định để tái lập chính xác và không đốt API quota.
> - Ở `S4`, số token là `600/500` vì chi phí token của 1 lượt chỉ biết *sau khi* worker hoàn tất; `BudgetTracker.check_before_step()` chặn đúng trước khi chạy worker kế tiếp (`payments`).
> - Ở `S1`, cấu hình `failure_threshold=3` để kiểm chứng hồi phục sau 2 lỗi tạm thời liên tiếp (`429` + `503`), còn `S5` giữ `failure_threshold=2` để kiểm chứng circuit breaker mở.
> - Ở `S3`, `server_db` (mô phỏng server đích) được **tách biệt hoàn toàn** khỏi `client_ledger` (phía orchestrator) để đảm bảo request retry thực sự chạm server lần 2 và server tự dedup theo `idempotency_key`.

## Cách chạy
```bash
python -B -m unittest -v test_o02.py
python -B chay_thu.py
```

## Đối chiếu checklist AIM (`O02`)
- **`/roadmap` `c0`** (`Phân biệt lỗi tạm thời và lỗi vĩnh viễn`): `classify_error()` trong [resilience.py](resilience.py), kiểm chứng bằng `test_error_taxonomy` và `S1`/`S2`.
- **`/roadmap` `c1`** (`Retry có giới hạn, có backoff và không lặp tác dụng phụ`): `run_with_retry()` + `compute_backoff()` + `IdempotencyLedger` (`server_writes=1` trong `S3`).
- **`/roadmap` `c2`** (`Hết ngân sách thì trả kết quả tốt nhất kèm trạng thái`): `S4` trả `status=partial_budget_exhausted`, `completed=['database']`, `exhausted_reason='tokens (600 >= 500)'`.
- **DoD M6 mục 2 (`O02`)**: Đủ 5 chiều ngân sách (`time`, `steps`, `tokens`, `cost_usd`, `concurrency`) + `max_retries_per_run` và fallback an toàn.
- **DoD M6 mục 4 (chung)**: Graceful degradation ở `S2` (`auth` lỗi 401 nhưng `gateway` vẫn hoàn tất).
