# Log chạy thật O02 — Retries, Circuit Breaker, Idempotency & Budgets

| Kịch bản | Trạng thái | Workers xong / lỗi | Retries | Tokens | Cost (USD) | Ghi chú |
|---|---|---|---:|---:|---:|---|
| `S1_transient_recovery` | `complete` | 2 / 0 | 2/2 | 398/4000 | 0.000075 | 429 (Retry-After) + 503 -> hồi phục lượt 3; max_retries_per_run=2 (<=20% của 10 steps) |
| `S2_permanent_no_retry` | `partial_worker_failed` | 1 / 1 | 0/2 | 240/3000 | 0.000042 | 401 lỗi vĩnh viễn -> dừng ngay (0 retry), gateway vẫn hoàn tất |
| `S3_idempotent_side_effect` | `complete` | 1 / 0 | 1/2 | 200/3000 | 0.000035 | timeout sau khi server ghi -> request retry chạm server lần 2, server dedup bằng idempotency_key (writes=1) |
| `S4_budget_exhausted_best_so_far` | `partial_budget_exhausted` | 1 / 1 | 0/2 | 600/500 | 0.000114 | trần max_tokens=500 -> dừng an toàn và trả phần đã xong |
| `S5_circuit_breaker` | `recovered` | - | - | - | - | 529 x2 -> open (chặn fail-fast) -> half_open probe OK -> closed |

## Chi tiết sự kiện tool lỗi & phục hồi

### S1_transient_recovery
- `{"target": "database-live", "attempt": 1, "outcome": "ok"}`
- `{"target": "payments", "attempt": 1, "outcome": "error", "error_kind": "transient", "status_code": 429, "error": "ToolError: 429 Too Many Requests", "action": "retry", "backoff_s": 0.15, "honored_retry_after": true}`
- `{"target": "payments", "attempt": 2, "outcome": "error", "error_kind": "transient", "status_code": 503, "error": "ToolError: 503 Service Unavailable", "action": "retry", "backoff_s": 0.0693, "honored_retry_after": false}`
- `{"target": "payments", "attempt": 3, "outcome": "ok"}`

### S2_permanent_no_retry
- `{"target": "auth", "attempt": 1, "outcome": "error", "error_kind": "permanent", "status_code": 401, "error": "ToolError: 401 Invalid API token", "action": "stop_no_retry"}`
- `{"target": "gateway", "attempt": 1, "outcome": "ok"}`

### S3_idempotent_side_effect
- `{"target": "database", "attempt": 1, "outcome": "ok"}`
- `{"target": "create_incident_ticket", "attempt": 1, "outcome": "error", "error_kind": "transient", "status_code": 504, "error": "ToolError: 504 timeout sau khi server đã tạo ticket", "action": "retry", "backoff_s": 0.0163, "honored_retry_after": false}`
- `{"target": "create_incident_ticket", "attempt": 2, "outcome": "ok"}`
- **Kiểm chứng không lặp tác dụng phụ (server_db tách biệt client ledger):** `network_attempts=2`, `server_writes=1`, `server_dedup_hits=1`, `ticket=TKT-101`

### S4_budget_exhausted_best_so_far
- `{"target": "database", "attempt": 1, "outcome": "ok"}`
- `{"target": "payments", "attempt": 1, "outcome": "budget_exhausted", "dimension": "tokens", "error": "Hết ngân sách [tokens]: tokens (600 >= 500)"}`
- **Lý do dừng ngân sách:** `tokens (600 >= 500)` | kết quả giữ lại: `['database']`

### S5_circuit_breaker
- `{"target": "scanner", "attempt": 1, "outcome": "error", "error_kind": "transient", "status_code": 529, "error": "ToolError: 529 Overloaded", "action": "stop_max_retries"}`
- `{"target": "scanner", "attempt": 1, "outcome": "error", "error_kind": "transient", "status_code": 529, "error": "ToolError: 529 Overloaded", "action": "stop_max_retries"}`
- `{"target": "scanner", "attempt": 1, "outcome": "circuit_open_skip"}`
- `{"target": "scanner", "attempt": 1, "outcome": "ok"}`
- **Chuyển trạng thái circuit:** `[{'from': 'closed', 'to': 'open', 'reason': 'ToolError: 529 Overloaded'}, {'from': 'open', 'to': 'half_open', 'reason': 'reset_timeout_elapsed'}, {'from': 'half_open', 'to': 'closed', 'reason': 'probe_or_call_succeeded'}]`
