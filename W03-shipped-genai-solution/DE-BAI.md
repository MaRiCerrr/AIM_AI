# Đề bài W03 — Shipped GenAI solution

- **Module:** M7 · Workflow (`Workflow & RAG`)
- **Mô tả gốc (`/roadmap?item=32#item-32`):** Một giải pháp chạy được từ đầu tới cuối cho nhu cầu thật. Bài mẫu: trợ lý viết release notes.
- **Cần nộp:** Link giải pháp đang chạy, kèm cách theo dõi và cách rollback.
- **Tự kiểm:** `c0` Có người phụ trách, cách theo dõi và cách rollback. `c1` Ghim phiên bản model và có kênh nhận góp ý của người dùng.
- **DoD liên quan:** `met-g7-03` — `Ships an end-to-end GenAI solution with tests, owner, kill switch and rollback (W03).`
- **Case study gốc:** *Release-notes assistant* (áp dụng cho hệ thống đặt phòng họp BookRoom)
- **Mục tiêu:** Đóng gói một hệ thống GenAI end-to-end có thể triển khai và vận hành thật, giải quyết nhu cầu người dùng rõ ràng: chuyển danh sách thay đổi (PR/commit) thành **Release Notes** đã kiểm chứng bằng chứng (citation `change_id`), kèm đầy đủ kiểm soát vận hành.

## Thành phần bắt buộc theo kiến thức gốc & Evaluation Gateway
1. **End-to-end pipeline:** Input → Sanitize/Validate → Model (pinned version) → Hallucination & secret guard → Markdown render → HTTP service (`server.py`) → Monitoring.
2. **Ownership & Runbook:** Khai báo rõ chủ sở hữu dịch vụ, kênh on-call, escalation path (`config.py`, `RUNBOOK.md`).
3. **Kill switch & Rollback:**
   - Kill switch qua env (`W03_KILL_SWITCH=true`) hoặc API runtime (`POST /admin/kill-switch`).
   - Rollback tức thì (`POST /admin/rollback` → `v0.9.0-baseline` chạy xác định, không gọi LLM).
4. **Model version pinning:** Khóa cứng `gemini-3.5-flash-lite` và `prompt_version = v1.1.0`.
5. **Non-functional requirements (NFRs / SLOs):** `latency_p95`, `cost_per_task`, `availability`, `data_residency` (`store: False`).
6. **Observability:** Ghi trace JSONL đầy đủ `trace_id`, `idempotency_key`, `tool_calls`, `prompt_hash`, token usage, chi phí, latency, trạng thái SLO, outcome.
7. **User feedback loop & monitoring:** `POST /feedback` lưu vào `feedback.jsonl` gắn với `trace_id`; `compute_monitoring_report()` kiểm tra SLO & cảnh báo drift; `sample_for_human_review()` lấy mẫu hậu kiểm người thật.
8. **Guards & Tests:**
   - Input gate chặn dữ liệu lỗi + ghi `dlq.jsonl`.
   - Lọc prompt injection trong mô tả PR.
   - Hallucination guard loại bỏ gạch đầu dòng thiếu citation `change_id` thật & ẩn secret nếu rò rỉ.
   - Idempotency cache tránh lặp tác dụng phụ và tốn token khi replay.
   - Bộ test offline (`test_w03.py`) pass 100% trước khi chạy live.
