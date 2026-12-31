# Log smoke test qua HTTP — W03

- **Dịch vụ:** http://127.0.0.1:8080
- **Thời điểm (UTC):** 2026-12-31T07:57:31+00:00
- **Kết quả:** 11/11 bước đúng kỳ vọng

| Bước | HTTP | Kết quả | Chi tiết |
|---|---:|---|---|
| GET /health | 200 | OK | `{"status": "ok", "active_release": "v1.0.0", "kill_switch": false, "pinned_model_version": "gemini-3.5-flash-lite"}` |
| POST /generate | 200 | OK | `{"status": "ok", "trace_id": "w03-6c091fdd", "model_version": "gemini-3.5-flash-lite", "replayed_from_cache": true, "latency_s": 0.0, "error": ""}` |
| POST /feedback (góp ý không có rating) | 400 | OK | `{"error": "Thiếu trace_id hoặc rating."}` |
| POST /admin/kill-switch không token | 401 | OK | `{"error": "Thiếu hoặc sai X-Admin-Token / Bearer token."}` |
| Bật kill switch | 200 | OK | `{"kill_switch": true}` |
| POST /generate khi kill switch bật | 503 | OK | `{"status": "killed"}` |
| Tắt kill switch | 200 | OK | `{"kill_switch": false}` |
| Rollback về v0.9.0-baseline | 200 | OK | `{"active_release": "v0.9.0-baseline"}` |
| POST /generate sau rollback | 200 | OK | `{"status": "ok_rollback", "trace_id": "w03-5b6f48c8", "model_version": "deterministic-template-v0.9.0", "replayed_from_cache": false, "latency_s": 0.0, "error": ""}` |
| Trả lại release ban đầu | 200 | OK | `{"active_release": "v1.0.0"}` |
| GET /metrics | 200 | OK | `{"availability_pct": 100.0, "latency_p95_s": 4.484, "avg_cost_usd": 0.000571, "error_rate": 0.0, "alerts": []}` |
