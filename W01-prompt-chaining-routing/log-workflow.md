# Log chạy W01 — Prompt chaining & routing (Ticket -> Classify -> Gate -> Route -> Test)

- **Model:** `gemini-3.5-flash-lite`
- **Ngưỡng tin cậy Router:** `CONFIDENCE_THRESHOLD = 0.75`
- **Giới hạn an toàn:** `RUN_TIMEOUT_S = 120.0s`, `MAX_STAGE_RETRIES = 3` (chỉ lỗi tạm thời, backoff + jitter)
- **Prompt caching prefix:** hash `b74b06a86e36` (tách riêng prefix tĩnh dùng chung cho Stage 1 & Stage 3)

## 1. Bảng tổng hợp các lượt chạy

| Ticket | Kịch bản | Trạng thái | Phân loại (conf) | Tuyến (route) | Stage LLM đã gọi | Tokens (cached) | Thời gian (s) | DLQ |
|---|---|---|---|---|---|---:|---:|---|
| `TKT-01` | `live` | `completed` | `bug` (0.95) | `generate_bug_regression_tests` | `classify, generate_tests` | 1699 (0) | 6.00 | Không |
| `TKT-02` | `live` | `completed` | `feature` (1.0) | `generate_feature_acceptance_tests` | `classify, generate_tests` | 1572 (0) | 9.03 | Không |
| `TKT-03` | `live` | `completed` | `security` (1.0) | `generate_security_tests` | `classify, generate_tests` | 1618 (0) | 9.09 | Không |
| `TKT-04` | `live` | `escalated_low_confidence` | `ambiguous` (0.9) | `escalate_human` | `classify` | 499 (0) | 4.12 | Không |
| `TKT-05` | `live` | `escalated_docs_queue` | `docs` (1.0) | `escalate_docs_queue` | `classify` | 527 (0) | 4.42 | Không |
| `TKT-01` | `gate1-fail-fast` | `stopped_gate_1` | `database_magic` (1.35) | — | `classify` | 247 (0) | 0.00 | Có (`gate_1_classification`) |
| `TKT-BAD-INPUT` | `input-gate-fail` | `stopped_input_gate` | — | — | `[]` | 0 (0) | 0.00 | Có (`input_gate`) |

## 2. Log chi tiết một lần dừng đúng ở bước giữa (`Gate 1` fail-fast)

- **Trace ID:** `wf-90d3298dda`
- **Ticket:** `TKT-01` — Lỗi đặt trùng phòng họp khi hai người bấm xác nhận cùng lúc
- **Trạng thái cuối:** `stopped_gate_1`
- **Stage LLM đã gọi:** `['classify']` *(xác nhận `generate_tests` KHÔNG được gọi)*
- **Lỗi phát hiện ở `gate_1_classification`:**
  - `category không hợp lệ: 'database_magic' (cho phép: ['ambiguous', 'bug', 'docs', 'feature', 'security', 'unknown'])`
  - `priority không hợp lệ: 'P9' (cho phép: ['P0', 'P1', 'P2', 'P3'])`
  - `confidence ngoài phạm vi [0, 1]: 1.35`
  - `citations[0] không khớp nguyên văn với ticket: 'đoạn trích không hề tồn tại trong ticket'`
- **Trace từng bước:**
```json
[
  {
    "stage": "input_gate",
    "status": "pass",
    "duration_s": 0.0,
    "reason": "Đủ trường bắt buộc",
    "attempts": 1,
    "tokens": {
      "input_tokens": 0,
      "output_tokens": 0,
      "cached_tokens": 0,
      "total_tokens": 0
    },
    "detail": {
      "errors": []
    }
  },
  {
    "stage": "classify",
    "status": "ok",
    "duration_s": 0.0,
    "reason": "Đã phân loại ticket",
    "attempts": 1,
    "tokens": {
      "input_tokens": 185,
      "output_tokens": 62,
      "cached_tokens": 0,
      "total_tokens": 247
    },
    "detail": {
      "raw_output": {
        "category": "database_magic",
        "priority": "P9",
        "confidence": 1.35,
        "rationale": "Bịa category ngoài danh sách và confidence > 1.0.",
        "citations": [
          "đoạn trích không hề tồn tại trong ticket"
        ]
      }
    }
  },
  {
    "stage": "gate_1_classification",
    "status": "fail",
    "duration_s": 0.0,
    "reason": "category không hợp lệ: 'database_magic' (cho phép: ['ambiguous', 'bug', 'docs', 'feature', 'security', 'unknown']); priority không hợp lệ: 'P9' (cho phép: ['P0', 'P1', 'P2', 'P3']); confidence ngoài phạm vi [0, 1]: 1.35; citations[0] không khớp nguyên văn với ticket: 'đoạn trích không hề tồn tại trong ticket'",
    "attempts": 1,
    "tokens": {
      "input_tokens": 0,
      "output_tokens": 0,
      "cached_tokens": 0,
      "total_tokens": 0
    },
    "detail": {
      "errors": [
        "category không hợp lệ: 'database_magic' (cho phép: ['ambiguous', 'bug', 'docs', 'feature', 'security', 'unknown'])",
        "priority không hợp lệ: 'P9' (cho phép: ['P0', 'P1', 'P2', 'P3'])",
        "confidence ngoài phạm vi [0, 1]: 1.35",
        "citations[0] không khớp nguyên văn với ticket: 'đoạn trích không hề tồn tại trong ticket'"
      ]
    }
  }
]
```
- **Bản ghi Dead-Letter Queue (`dlq.jsonl`):**
```json
{
  "trace_id": "wf-90d3298dda",
  "ticket_id": "TKT-01",
  "failed_stage": "gate_1_classification",
  "stop_reason": "stopped_gate_1",
  "errors": [
    "category không hợp lệ: 'database_magic' (cho phép: ['ambiguous', 'bug', 'docs', 'feature', 'security', 'unknown'])",
    "priority không hợp lệ: 'P9' (cho phép: ['P0', 'P1', 'P2', 'P3'])",
    "confidence ngoài phạm vi [0, 1]: 1.35",
    "citations[0] không khớp nguyên văn với ticket: 'đoạn trích không hề tồn tại trong ticket'"
  ],
  "timestamp_utc": "2026-12-31T04:39:49Z"
}
```

## 3. Log nhánh dự phòng (`escalate_human`) khi router không chắc

- **Trace ID:** `wf-af4a409538` | **Ticket:** `TKT-04` — Màn hình lịch hơi lạ lúc chiều
- **Phân loại Stage 1:** `ambiguous` (confidence=`0.9`, rationale: *Ticket không cung cấp thông tin cụ thể về lỗi, không rõ tính năng nào bị ảnh hưởng, không có bước tái hiện rõ ràng và người báo cáo cũng không chắc chắn liệu có lỗi xảy ra hay không.*)
- **Quyết định Router:** `escalate_human` — Phân loại 'ambiguous' cần người triage xác nhận trước khi sinh test.
- **Stage LLM đã gọi:** `['classify']` *(không sinh test đoán mò)*

## 4. Mẫu kết quả hoàn chỉnh (`TKT-01` — `BookRoom Regression Test Suite - Race Condition Duplicate Booking`)

- **Trace ID:** `wf-1da39f9abb` | **Tuyến:** `generate_bug_regression_tests` | **Tokens:** `1699`

- **`TC-01` (`regression`)** — Tái hiện lỗi đặt trùng phòng họp khi xác nhận đồng thời
  - *Kỳ vọng:* Một yêu cầu nhận HTTP 201 thành công, yêu cầu còn lại nhận HTTP 409 Conflict kèm thông báo phòng đã được đặt, không tạo 2 bản ghi trùng lịch.
  - *Trích dẫn gốc:* "hệ thống trả HTTP 200 cho cả hai và tạo 2 bản ghi trùng lịch trong bảng bookings"
- **`TC-02` (`positive`)** — Kiểm chứng trạng thái mong đợi khi có tranh chấp đặt phòng
  - *Kỳ vọng:* chỉ 1 yêu cầu thành công (HTTP 201), yêu cầu còn lại nhận HTTP 409 Conflict kèm thông báo phòng đã được đặt.
  - *Trích dẫn gốc:* "chỉ 1 yêu cầu thành công (HTTP 201), yêu cầu còn lại nhận HTTP 409 Conflict kèm thông báo phòng đã được đặt"
