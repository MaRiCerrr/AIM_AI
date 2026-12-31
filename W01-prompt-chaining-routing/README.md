# W01 — Prompt chaining & routing

Bài thực hành module **M7 · Workflow (`Workflow & RAG`)** cho bài mẫu: **phân loại ticket rồi sinh test** (BookRoom Ticket-to-Test workflow).

- **Trạng thái:** Đã chạy thật với `gemini-3.5-flash-lite` và pass 15/15 unit test offline. **Chưa push & chưa điền form** (chờ xác nhận phần Agent và yêu cầu điền sau).
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Log chạy:** [log-workflow.md](log-workflow.md) | dữ liệu thô: [run-result.json](run-result.json) | DLQ: [dlq.jsonl](dlq.jsonl)

## Kiến trúc workflow (đồ thị acyclic cố định)

```text
Input Gate (Gate 0, deterministic)
  └─ fail -> stopped_input_gate (DLQ, không gọi LLM)
  ▼
Stage 1: Ticket Classifier (LLM, SHARED_SYSTEM_PREFIX)
  └─ transient error (max 3, backoff + jitter) -> dlq_retry_exhausted
  ▼
Gate 1: Programmatic Classification Gate (deterministic, fail-fast)
  └─ invalid JSON / category / priority / confidence / citation -> stopped_gate_1 (DLQ, KHÔNG gọi Stage 3)
  ▼
Stage 2: Router (deterministic, CONFIDENCE_THRESHOLD = 0.75)
  ├─ category in {ambiguous, unknown} hoặc confidence < 0.75 -> escalate_human
  ├─ category == docs                                         -> escalate_docs_queue (bỏ qua sinh test code)
  └─ bug / feature / security                                 -> generate_*_tests
  ▼
Stage 3: Test Case Generator (LLM, SHARED_SYSTEM_PREFIX + route prompt)
  ▼
Gate 2: Programmatic Test Suite Gate (deterministic, fail-fast)
  └─ thiếu ca test / trùng id / citation lệch nguyên văn / thiếu test security -> stopped_gate_2 (DLQ)
  ▼
completed
```

## Cấu trúc thư mục
- `workflow.py`: Toàn bộ workflow acyclic, Gate 0/1/2 xác định (mỗi test case dùng `citations: list[str]` rời rạc thay vì 1 chuỗi ghép), Router với ngưỡng `0.75` + nhánh dự phòng `escalate_human`, timeout toàn lượt `120s` (truyền `remaining_timeout` xuống `call_model()`, tính cả retry và backoff), helper `append_dlq()` ghi nối tiếp JSONL, tách `SHARED_SYSTEM_PREFIX` (hash `b74b06a86e36`) sẵn sàng cho prompt caching, ghi `StageTrace` và DLQ.
- `gemini.py`: Helper gọi Gemini Interactions API (retry lỗi tạm thời tối đa 3 lần, exponential backoff + jitter, đọc key từ env hoặc `../P01-ac-extraction/.env`, không ghi key ra log).
- `tickets.json`: 5 ticket thực tế (`bug`, `feature`, `security`, `ambiguous`, `docs`).
- `chay_thu.py`: Script chạy thật 5 ticket + 2 ca kiểm chứng dừng ở Gate 1 (fault-injection) và Gate 0 (input rỗng).
- `test_w01.py`: 15 unit test offline phủ gate checks (gồm output sai kiểu dữ liệu ở cả Gate 1 và Gate 2), giới hạn thời gian khi API treo, `citations[]` rời rạc, fail-fast, escalation, retry/DLQ, `compute_remaining_timeout`, `append_dlq`, timeout và tính acyclic.

## Kết quả chạy thật (`gemini-3.5-flash-lite`)

| Ticket | Kịch bản | Trạng thái | Phân loại (conf) | Tuyến | Stage LLM | Tokens (cached) | Thời gian (s) | DLQ |
|---|---|---|---|---|---|---:|---:|---|
| `TKT-01` | `live` | `completed` | `bug` (0.95) | `generate_bug_regression_tests` | `classify, generate_tests` | 1737 (0) | 9.48 | Không |
| `TKT-02` | `live` | `completed` | `feature` (1.0) | `generate_feature_acceptance_tests` | `classify, generate_tests` | 1641 (0) | 6.64 | Không |
| `TKT-03` | `live` | `completed` | `security` (1.0) | `generate_security_tests` | `classify, generate_tests` | 1658 (0) | 8.95 | Không |
| `TKT-04` | `live` | `escalated_low_confidence` | `ambiguous` (0.95) | `escalate_human` | `classify` | 482 (0) | 3.62 | Không |
| `TKT-05` | `live` | `escalated_docs_queue` | `docs` (1.0) | `escalate_docs_queue` | `classify` | 524 (0) | 7.45 | Không |
| `TKT-01` | `gate1-fail-fast` | `stopped_gate_1` | `database_magic` (1.35) | — | `classify` | 247 (0) | 0.00 | Có (`gate_1_classification`) |
| `TKT-BAD-INPUT` | `input-gate-fail` | `stopped_input_gate` | — | — | `[]` | 0 (0) | 0.00 | Có (`input_gate`) |

**Điểm nổi bật ghi nhận từ lượt chạy thật:**
- **Tất cả tuyến sinh test đều pass Gate 1 & Gate 2:** `TKT-01` (`bug`), `TKT-02` (`feature`), và `TKT-03` (`security`) đều hoàn tất (`completed`) với `citations: list[str]` khớp nguyên văn từng đoạn liền kề trong ticket gốc (kiểm tra `exact substring` hallucination guard).
- **Chứng minh fail-fast ở bước giữa (`stopped_gate_1`):** Ca `gate1-fail-fast` (`wf-4d864c7ef1`, *fault-injection mock*) bắt đủ 4 lỗi (`category` sai, `priority` sai, `confidence > 1.0`, `citations` bịa) và dừng ngay với `stage_calls = ['classify']` — `generate_tests` không hề được gọi.
- **Nhánh dự phòng `escalate_human` chặn cả trường hợp LLM tự tin rằng ticket mơ hồ (`TKT-04`):** Dù Gemini trả `confidence = 0.95` (> ngưỡng `0.75`), vì `category = "ambiguous"`, Router vẫn ép chuyển `escalate_human` và chỉ tốn `482` token (không đoán mò sinh test).
- **Nhánh nhẹ cho ticket tài liệu (`TKT-05`):** Phân loại `docs` (`confidence = 1.0`), Router chuyển `escalate_docs_queue`, tiết kiệm toàn bộ chi phí bước sinh test code.
- **Đã chạy lại trên code đã vá:** gate xử lý an toàn khi model trả sai kiểu, token vẫn được tính khi JSON hỏng, retry nằm trong hạn `120s`. Số liệu trong bảng trên là log mới nhất của lượt chạy này.
- **Ghi chú prompt caching:** Hiện `cached_tokens = 0` do API Gemini chỉ bật implicit caching khi prefix đủ lớn; mã nguồn đã tách sẵn `SHARED_SYSTEM_PREFIX` (`b74b06a86e36`) và theo dõi `cached_tokens` trên từng trace.

## Cách chạy
```bash
# Test offline (15 ca, không gọi API)
python -B -m unittest -v test_w01.py

# Chạy live + fault-injection + input-gate check
python -B chay_thu.py
```

## Đối chiếu checklist AIM (`W01`)
- **`/roadmap` `c0`** (`Output sai ở bước giữa thì dừng ngay`): `gate_1_classification` (`stopped_gate_1`, `wf-4d864c7ef1`) và `gate_2_tests` — kiểm chứng bằng `test_gate_1_fail_fast_stops_before_generator`, `test_gate_2_requires_security_negative_test`, [log-workflow.md](log-workflow.md) và [dlq.jsonl](dlq.jsonl).
- **`/roadmap` `c1`** (`Router có nhánh dự phòng cho trường hợp không chắc`): `route_ticket()` trong [workflow.py](workflow.py) dùng `CONFIDENCE_THRESHOLD = 0.75` và chuyển `ambiguous`/`unknown` hoặc điểm thấp sang `escalate_human` (`TKT-04`).
- **DoD M7 mục 1 (`met-g7-01`)** (`Builds a chained / routed workflow with gate checks and an escalate route (W01)`): Đã phủ đủ cả 3 lớp: chain có gate xác định (Gate 0/1/2), routing theo category + confidence, và nhánh dự phòng `escalate_human` + DLQ.
