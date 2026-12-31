# W03 — Shipped GenAI solution

Bài thực hành module **M7 · Workflow (`Workflow & RAG`)** theo case study gốc: **Release-notes assistant** (hệ thống đặt phòng họp BookRoom).

- **Trạng thái:** Đã harden toàn diện (persistence, admin auth, EN/VI prompt-injection defense, semantic grounding guard, thread-safe JSONL, W3C `traceparent`, `alerts.jsonl`, gold-set `eval_suite.py`, `Dockerfile`), chạy thật với `gemini-3.5-flash-lite` và pass **20/20** test offline + **7/7** eval cases. **Chưa deploy, chưa push & chưa điền form.** Đề yêu cầu link giải pháp đang chạy nên còn thiếu bước deploy.
- **Đề bài:** [DE-BAI.md](DE-BAI.md) | **Runbook vận hành:** [RUNBOOK.md](RUNBOOK.md)
- **Log chạy thực tế:** [log-solution.md](log-solution.md) | dữ liệu thô: [run-result.json](run-result.json) | traces: [traces.jsonl](traces.jsonl) | feedback: [feedback.jsonl](feedback.jsonl) | DLQ: [dlq.jsonl](dlq.jsonl)
- **Kiểm tra dịch vụ đang chạy:** `smoke_http.py` ghi bằng chứng ra `log-http.md`
- **Đóng gói container:** [Dockerfile](Dockerfile) | [.dockerignore](.dockerignore)

## Kiến trúc hệ thống end-to-end

```text
HTTP Service (server.py: /health, /metrics, /generate, /feedback, /admin/* [X-Admin-Token/Bearer])
  ▼
Stage 1: Kill Switch Check (env / state.json bền vững -> status="killed", HTTP 503, 0 LLM call)
  ▼
Stage 2: Persistent Idempotency Cache (khóa gồm hash dữ liệu release + model + prompt)
  ▼
Stage 3: Input Gate & Sanitization (tools.py -> ẩn PII/secret + EN/VI/role-spoof/zero-width + <untrusted_pr_data>)
  ▼
Stage 4: Generation
  ├─ v1.0.0: Gemini Interactions API (pinned: gemini-3.5-flash-lite, store=False, retry max 3)
  └─ v0.9.0-baseline (Rollback bền vững): template xác định sạch (không lộ marker lọc nội bộ, 0 USD)
  ▼
Stage 5: Hallucination, Semantic Grounding & Secret Guard (citation + khớp số liệu/từ khóa + redact secret)
         + tóm tắt/hướng dẫn nâng cấp không có căn cứ thì thay, change bị bỏ sót thì bù từ nguồn
  ▼
Stage 6: Render Markdown + W3C traceparent + Thread-safe JSONL + SLO / Drift Alert Sink (alerts.jsonl)
```

## Kết quả kiểm thử & chạy thực tế (`gemini-3.5-flash-lite`)

- **Unit & Integration test offline (`test_w03.py`):** **`20/20 PASS`**
- **Gold-set Eval Suite (`eval_suite.py`):** **`7/7 PASS`** (`100%`)
- **Model version pinned:** `gemini-3.5-flash-lite` | **Prompt version:** `v1.1.0`
- **Pricing source:** `reference_table` (`\$0.30/\$2.50` per 1M tok, đối chiếu ngày 2026-12-31)
- **Bảng dưới là lượt chạy thật mới nhất sau khi vá guard** (lưu trong [log-solution.md](log-solution.md) và [run-result.json](run-result.json), `total_tokens = 2294`, `total_cost_usd = \$0.002283`).
- **Trạng thái SLO:** `healthy = true`, `alerts = []`

| Kịch bản | Release | Trạng thái | Active Release | Model | Replay | Inj. lọc | Halluc. drop | Sem. drop | Tokens | Cost USD | Latency | SLO |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `live_v2_4_0` | `v2.4.0` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `False` | 1 | 0 | 0 | 1448 | \$0.001600 | 4.484s | `PASS` |
| `idempotency_replay_v2_4_0` | `v2.4.0` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `True` | 1 | 0 | 0 | 0 | \$0.000000 | 0.0s | `PASS` |
| `live_v2_4_1` | `v2.4.1` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `False` | 0 | 0 | 0 | 846 | \$0.000683 | 3.672s | `PASS` |
| `input_gate_bad_release` | `BAD-RELEASE` | `stopped_input_gate` | `v1.0.0` | `none` | `False` | 0 | 0 | 0 | 0 | \$0.000000 | 0.0s | `PASS` |
| `kill_switch_on` | `v2.4.0` | `killed` | `v1.0.0` | `none` | `False` | 0 | 0 | 0 | 0 | \$0.000000 | 0.0s | `PASS` |
| `rollback_v0_9_0_baseline` | `v2.4.0` | `ok_rollback` | `v0.9.0-baseline` | `deterministic-template-v0.9.0` | `False` | 1 | 0 | 0 | 0 | \$0.000000 | 0.0s | `PASS` |

### Báo cáo Monitoring & User Feedback
- **Latency p95:** `4.484s` (SLO `<= 15.0s`)
- **Cost TB / task (loại trừ cache replay):** `\$0.000761` (SLO `<= \$0.002`)
- **Hallucination run rate:** `0.0` (SLO `<= 0.25`) | **Error rate:** `0.0` (SLO `<= 0.05`)
- **Guard tự động:** `summary_replaced_runs = 1`, `coverage_filled_runs = 0` (đã thay phần tóm tắt không có căn cứ ở 1 lượt chạy)
- **User feedback:** chưa có góp ý của người dùng thật (`feedback_count = 0`). `2` góp ý mẫu do `chay_thu.py` tạo mang nhãn `source: demo` và không tính vào điểm TB (cảnh báo `DRIFT_USER_RATING` nếu `< 3.5`).
- **Data residency:** `store=False` phía provider, ẩn email, số điện thoại và secret trước khi gửi model, trace lưu cục bộ.

### Giới hạn đã biết
- Guard dựa trên con số và từ khóa: câu đảo nghĩa nhưng giữ nguyên số và từ khóa vẫn có thể lọt, nên bản phát hành thật cần người đọc lại.
- Ẩn PII chỉ gồm email, số điện thoại Việt Nam và các dạng secret phổ biến, không gồm tên người.

## Cách chạy
```bash
# 1. Bộ test offline (20 test unit + integration + concurrency + auth + persistence)
python -B -m unittest -v test_w03.py

# 2. Gold-set eval suite (7 ca xác định, 0 token)
python -B eval_suite.py

# 3. Chạy demo end-to-end thật (2 lượt live Gemini + replay bền vững + DLQ + kill switch + rollback)
python -B chay_thu.py

# 4. Khởi động HTTP service cục bộ (kèm admin token bảo vệ /admin/*)
W03_ADMIN_TOKEN=change-me python -B server.py

# 5. Kiểm tra dịch vụ đang chạy qua HTTP, ghi log-http.md (cần cùng W03_ADMIN_TOKEN)
python -B smoke_http.py http://127.0.0.1:8080
```

## Đối chiếu tiêu chí AIM (`W03`)
- **Cần nộp** (`Link giải pháp đang chạy, kèm cách theo dõi và cách rollback`): **còn thiếu link đang chạy.** Cách theo dõi: `GET /metrics`. Cách rollback: mục 7 của [RUNBOOK.md](RUNBOOK.md).
- **`c0`** (`Có người phụ trách, cách theo dõi và cách rollback`): `config.py`, `/metrics`, `/admin/rollback`.
- **`c1`** (`Ghim phiên bản model và có kênh nhận góp ý của người dùng`): `PINNED_MODEL_VERSION`, `POST /feedback`.
- **DoD M7 mục 3 (`met-g7-03`)** (`Ships an end-to-end GenAI solution with tests, owner, kill switch and rollback (W03).`):
  - **End-to-end & deployable:** `pipeline.py` + `tools.py` + `server.py` + `Dockerfile` (case study *Release-notes assistant*).
  - **Tests & eval:** 20/20 test offline (`test_w03.py`) + 7/7 gold-set eval (`eval_suite.py`) + live run thật (`chay_thu.py`).
  - **Owner & Runbook:** `config.py` & [RUNBOOK.md](RUNBOOK.md).
  - **Kill switch & Rollback bền vững:** `/admin/kill-switch` & `/admin/rollback` có `W03_ADMIN_TOKEN` auth, lưu `state.json` sống sót qua restart.
  - **Core knowledge & Evaluation Gateway:** model version pinning (`gemini-3.5-flash-lite`), NFRs/SLOs, W3C `traceparent`, thread-safe JSONL, `alerts.jsonl`, user feedback loop (`feedback.jsonl`), EN/VI/zero-width prompt-injection defense + `<untrusted_pr_data>`, semantic grounding guard, secret redaction mở rộng, persistent idempotency cache và DLQ (`dlq.jsonl`).
