# Runbook Vận hành — BookRoom Release-Notes Assistant (`W03`)

## 1. Ownership & Escalation
- **Service:** `bookroom-release-notes-assistant` (`v1.0.0`)
- **Owner:** Viet (AI Augmented Engineer) — Team `BookRoom Platform / AI Engineering`
- **On-call:** `oncall-bookroom-ai@example.local`
- **Escalation:** Tech Lead BookRoom Platform (SLA phản hồi <= 30 phút cho sự cố P1)
- **Chu kỳ review:** Hàng tuần (kiểm tra mẫu hậu kiểm người thật + drift SLO)

## 2. Đóng gói & Triển khai (Container-ready)
- Tệp `Dockerfile` và `.dockerignore` chạy bằng non-root user (`appuser`), kèm `HEALTHCHECK` gọi `/health`.
  ```bash
  docker build -t bookroom-release-notes:1.0.0 .
  docker run -d -p 8080:8080 \
    -v w03-data:/data \
    -e GEMINI_API_KEY="$GEMINI_API_KEY" \
    -e W03_ADMIN_TOKEN="$W03_ADMIN_TOKEN" \
    bookroom-release-notes:1.0.0
  ```

- **Bắt buộc gắn volume `/data`:** nơi lưu `state.json`, cache, trace, feedback, DLQ, alert. Không gắn thì tạo lại container sẽ đưa kill switch và rollback về mặc định.
- Sau khi triển khai, chạy `python -B smoke_http.py <URL>` để kiểm tra 11 bước và lưu `log-http.md`.

## 3. NFRs & SLOs
| Chỉ số | Mục tiêu SLO | Hành động khi vượt ngưỡng |
|---|---|---|
| Latency p95 | `<= 15.0s` | Kiểm tra độ trễ Gemini / tăng timeout tạm thời hoặc rollback baseline |
| Cost per task (TB) | `<= $0.002` | Kiểm tra kích thước input, kích hoạt idempotency cache bền vững |
| Availability (`availability_pct` ở `/metrics`) | `>= 99.5%` | Chuyển sang `v0.9.0-baseline` (không phụ thuộc LLM) |
| Hallucination drop rate | `<= 25%` | Xem trace bị drop (`hallucinations_dropped`, `semantic_mismatches_dropped`), rollback nếu cần |
| Error rate | `<= 5%` | Kiểm tra `dlq.jsonl`, bật kill switch nếu lỗi lan rộng |
| Data residency | `store=False` | Không lưu prompt/output phía provider; ẩn email, số điện thoại, secret trước khi gửi; log lưu cục bộ |

## 4. Model Version Pinning & Prompt Version
- **Model chính (pinned):** `gemini-3.5-flash-lite` (tuyệt đối không dùng alias trôi nổi `:latest`).
- **Model dự phòng (rollback):** `deterministic-template-v0.9.0` (0 token, 0 USD).
- **Prompt version:** `v1.1.0` (mỗi trace lưu `prompt_hash`, `traceparent` và `span_id` theo chuẩn W3C).

## 5. Xác thực quản trị (`W03_ADMIN_TOKEN`)
Mọi endpoint quản trị (`/admin/kill-switch`, `/admin/rollback`) áp dụng cơ chế **fail-closed**:
- Trả HTTP `503` nếu chưa cấu hình biến môi trường `W03_ADMIN_TOKEN`.
- Trả HTTP `401` nếu thiếu hoặc sai header `X-Admin-Token` / `Authorization: Bearer <token>` (so sánh hằng thời gian bằng `hmac.compare_digest`).

## 6. Kill Switch (Dừng khẩn cấp — lưu bền vững `state.json`)
- **Qua biến môi trường:** `W03_KILL_SWITCH=true python -B server.py`
- **Qua runtime API (có auth token, tự lưu `state.json` sống sót qua restart):**
  ```bash
  curl -X POST http://127.0.0.1:8080/admin/kill-switch \
    -H "Content-Type: application/json" \
    -H "X-Admin-Token: $W03_ADMIN_TOKEN" \
    -d '{"enabled": true, "reason": "Sự cố quota API"}'
  ```
- **Hành vi khi bật:** Trả HTTP `503` kèm thông báo tạm dừng an toàn, **không gọi LLM**, vẫn ghi `traces.jsonl` (`status: "killed"`).

## 7. Rollback Procedure (lưu bền vững `state.json`)
- **Rollback tức thì về `v0.9.0-baseline`:**
  ```bash
  curl -X POST http://127.0.0.1:8080/admin/rollback \
    -H "Content-Type: application/json" \
    -H "X-Admin-Token: $W03_ADMIN_TOKEN" \
    -d '{"target_release": "v0.9.0-baseline"}'
  ```
- **Hành vi:** Sinh bản release notes xác định sạch sẽ (không lộ marker lọc nội bộ), giữ đầy đủ citation và format Markdown, 0 token.

## 8. DLQ, Replay Idempotent & Drift Alert Sink
- Request lỗi input gate, timeout, output gate hoặc model error (sau tối đa 3 lần retry tạm thời với backoff + jitter) được ghi an toàn đa luồng (`threading.Lock`) vào `dlq.jsonl`.
- `idempotency_cache.json` lưu bền vững khóa `sha256(release_id|active_release|prompt_version|model|hash dữ liệu release)` sống sót qua restart server.
- `GET /metrics` tự động ghi cảnh báo vào `alerts.jsonl` mỗi khi vi phạm ngưỡng SLO hoặc điểm phản hồi người dùng `< 3.5/5.0`.

- `force_replay: true` ở `/generate` (sinh lại, tốn token) cần admin token. `/feedback` chỉ nhận `trace_id` có thật.
- Mã HTTP của `/generate`: `422` input sai, `502` model lỗi hoặc output không qua guard, `503` kill switch, `504` quá hạn.

## 9. Security Controls
- `store=False`, API key & admin token đọc từ env/`.env` (không commit, không log).
- Chuẩn hóa ký tự zero-width, lọc prompt injection EN/VI/role-spoof ở `tools.py` + bọc dữ liệu trong `<untrusted_pr_data>...</untrusted_pr_data>`.
- Guard ngữ nghĩa kiểm tra **con số + từ khóa** của từng bullet đối chiếu trực tiếp với `change_id` nguồn.
- Redact secret mở rộng: Google `AIza...`, OpenAI `sk-...`, GitHub `ghp_...`, AWS `AKIA...`, Bearer token, private key, `GEMINI_API_KEY=...`.
