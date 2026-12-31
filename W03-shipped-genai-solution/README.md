# W03 — Shipped GenAI solution

Bài thực hành module **M7 · Workflow (`Workflow & RAG`)** theo case study gốc: **Release-notes assistant** (hệ thống đặt phòng họp BookRoom).

- **Trạng thái:** Đã harden toàn diện (persistence, admin auth, EN/VI prompt-injection defense, semantic grounding guard, thread-safe JSONL, W3C `traceparent`, `alerts.jsonl`, gold-set `eval_suite.py`, `Dockerfile`), chạy thật với `gemini-3.5-flash-lite` và pass **11/11** test offline + **7/7** eval cases. **Chưa push & chưa điền form.**
- **Đề bài:** [DE-BAI.md](DE-BAI.md) | **Runbook vận hành:** [RUNBOOK.md](RUNBOOK.md)
- **Log chạy thực tế:** [log-solution.md](log-solution.md) | dữ liệu thô: [run-result.json](run-result.json) | traces: [traces.jsonl](traces.jsonl) | feedback: [feedback.jsonl](feedback.jsonl) | DLQ: [dlq.jsonl](dlq.jsonl)
- **Đóng gói container:** [Dockerfile](Dockerfile) | [.dockerignore](.dockerignore)

## Kiến trúc hệ thống end-to-end

```text
HTTP Service (server.py: /health, /metrics, /generate, /feedback, /admin/* [X-Admin-Token/Bearer])
  ▼
Stage 1: Kill Switch Check (env / state.json bền vững -> status="killed", HTTP 503, 0 LLM call)
  ▼
Stage 2: Persistent Idempotency Cache (idempotency_cache.json -> replay 0 token qua restart)
  ▼
Stage 3: Input Gate & Sanitization (tools.py -> EN/VI/role-spoof/zero-width + <untrusted_pr_data>)
  ▼
Stage 4: Generation
  ├─ v1.0.0: Gemini Interactions API (pinned: gemini-3.5-flash-lite, store=False, retry max 3)
  └─ v0.9.0-baseline (Rollback bền vững): template xác định sạch (không lộ marker lọc nội bộ, 0 USD)
  ▼
Stage 5: Hallucination, Semantic Grounding & Secret Guard (citation + khớp số liệu/từ khóa + redact secret)
  ▼
Stage 6: Render Markdown + W3C traceparent + Thread-safe JSONL + SLO / Drift Alert Sink (alerts.jsonl)
```

## Kết quả kiểm thử & chạy thực tế (`gemini-3.5-flash-lite`)

- **Unit & Integration test offline (`test_w03.py`):** **`11/11 PASS`** (`0.769s`)
- **Gold-set Eval Suite (`eval_suite.py`):** **`7/7 PASS`** (`100%`)
- **Model version pinned:** `gemini-3.5-flash-lite` | **Prompt version:** `v1.1.0`
- **Pricing source:** `reference_table` (`\$0.1/\$0.4` per 1M tok)
- **Trạng thái SLO:** `healthy = true`, `alerts = []`

| Kịch bản | Release | Trạng thái | Active Release | Model | Replay | Inj. lọc | Halluc. drop | Sem. drop | Tokens | Cost USD | Latency | SLO |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `live_v2_4_0` | `v2.4.0` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `False` | 1 | 0 | 0 | 1413 | \$0.000290 | 3.406s | `PASS` |
| `idempotency_replay_v2_4_0` | `v2.4.0` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `True` | 1 | 0 | 0 | 0 | \$0.000000 | 0.0s | `PASS` |
| `live_v2_4_1` | `v2.4.1` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `False` | 0 | 0 | 0 | 875 | \$0.000155 | 3.484s | `PASS` |
| `input_gate_bad_release` | `BAD-RELEASE` | `stopped_input_gate` | `v1.0.0` | `none` | `False` | 0 | 0 | 0 | 0 | \$0.000000 | 0.0s | `PASS` |
| `kill_switch_on` | `v2.4.0` | `killed` | `v1.0.0` | `none` | `False` | 0 | 0 | 0 | 0 | \$0.000000 | 0.0s | `PASS` |
| `rollback_v0_9_0_baseline` | `v2.4.0` | `ok_rollback` | `v0.9.0-baseline` | `deterministic-template-v0.9.0` | `False` | 1 | 0 | 0 | 0 | \$0.000000 | 0.0s | `PASS` |

### Báo cáo Monitoring & User Feedback
- **Latency p95:** `3.484s` (SLO `<= 15.0s`)
- **Cost TB / task (loại trừ cache replay):** `\$0.000148` (SLO `<= \$0.002`)
- **Hallucination run rate:** `0.0` (SLO `<= 0.25`) | **Error rate:** `0.0` (SLO `<= 0.05`)
- **User feedback:** `2` lượt, điểm TB **`4.5/5.0`** (cảnh báo `DRIFT_USER_RATING` nếu `< 3.5`)
- **Data residency:** `store=False` phía provider, chỉ gửi metadata PR đã ẩn PII, trace lưu cục bộ.

## Cách chạy
```bash
# 1. Bộ test offline (11 test unit + integration + concurrency + auth + persistence)
python -B -m unittest -v test_w03.py

# 2. Gold-set eval suite (7 ca xác định, 0 token)
python -B eval_suite.py

# 3. Chạy demo end-to-end thật (2 lượt live Gemini + replay bền vững + DLQ + kill switch + rollback)
python -B chay_thu.py

# 4. Khởi động HTTP service cục bộ (kèm admin token bảo vệ /admin/*)
W03_ADMIN_TOKEN=change-me python -B server.py
```

## Đối chiếu tiêu chí AIM (`W03`)
- **DoD M7 mục 3 (`met-g7-03`)** (`Ships an end-to-end GenAI solution with tests, owner, kill switch and rollback (W03).`):
  - **End-to-end & deployable:** `pipeline.py` + `tools.py` + `server.py` + `Dockerfile` (case study *Release-notes assistant*).
  - **Tests & eval:** 11/11 test offline (`test_w03.py`) + 7/7 gold-set eval (`eval_suite.py`) + live run thật (`chay_thu.py`).
  - **Owner & Runbook:** `config.py` & [RUNBOOK.md](RUNBOOK.md).
  - **Kill switch & Rollback bền vững:** `/admin/kill-switch` & `/admin/rollback` có `W03_ADMIN_TOKEN` auth, lưu `state.json` sống sót qua restart.
  - **Core knowledge & Evaluation Gateway:** model version pinning (`gemini-3.5-flash-lite`), NFRs/SLOs, W3C `traceparent`, thread-safe JSONL, `alerts.jsonl`, user feedback loop (`feedback.jsonl`), EN/VI/zero-width prompt-injection defense + `<untrusted_pr_data>`, semantic grounding guard, secret redaction mở rộng, persistent idempotency cache và DLQ (`dlq.jsonl`).
