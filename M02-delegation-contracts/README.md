# M02 · Delegation contracts (Hợp đồng giao việc giữa agent cha và agent con)

Triển khai quy trình **Delegation contracts** đúng theo case study M02: **tách riêng review bảo mật và review hiệu năng** trên file dịch vụ mẫu [`target_service/search_service.py`](target_service/search_service.py) (cài sẵn 4 lỗi bảo mật `SEC-01..04` và 4 lỗi hiệu năng `PERF-01..04`). Mỗi worker nhận một bản giao việc JSON độc lập đủ trường (`objective`, `scope`, `out_of_scope`, `inputs` kèm SHA-256, `allowed_tools`, `output_format`, `effort_budget`, `stop_condition`, `acceptance_criteria`, `provenance_requirements`), chạy trong ngữ cảnh cô lập với tool chỉ đọc, và chỉ trả về **kết quả rút gọn kèm bằng chứng trích dẫn nguyên văn**.

## Cấu trúc thư mục
- [`DE-BAI.md`](DE-BAI.md) — Yêu cầu lộ trình (`/roadmap` · `item-25`), DoD M5 mục 2 (`met-g5-02`), topology AG 13 và nguyên tắc untrusted input AG 14.
- [`target_service/search_service.py`](target_service/search_service.py) — Dịch vụ mẫu (91 dòng, cài sẵn 4 lỗi bảo mật + 4 lỗi hiệu năng).
- [`briefs/security_review.json`](briefs/security_review.json) — Bản giao việc `M02-SEC-01` cho `security-reviewer`.
- [`briefs/performance_review.json`](briefs/performance_review.json) — Bản giao việc `M02-PERF-01` cho `performance-reviewer`.
- [`contracts.py`](contracts.py) — Validator xác định: kiểm tra brief + SHA-256 input, cấm tool nguy hiểm/ủy quyền tiếp, kiểm tra output schema (coi output worker là untrusted input), chặn rò rỉ transcript, và **hallucination guard** đối chiếu snippet từng dòng với file nguồn.
- [`tools.py`](tools.py) — Kho tool chỉ đọc (`read_file_lines`, `search_code`), chặn path traversal và tool ngoài `allowed_tools`.
- [`delegator.py`](delegator.py) — Agent cha thực thi ủy quyền: giới hạn `delegation_depth_cap = 1`, `max_turns`/`max_tokens`/`max_wall_seconds`, `max_retries = 1` kèm brief tinh chỉnh nêu rõ lỗi, idempotency key (`{run_id}:{brief_id}:attempt-{attempt}`), chỉ lưu telemetry rút gọn.
- [`gemini.py`](gemini.py) — Wrapper gọi Gemini Interactions API (`gemini-3.5-flash-lite`, `store: false`).
- [`chay_thu.py`](chay_thu.py) — Script chạy thật 2 worker độc lập.
- [`test_m02.py`](test_m02.py) — 13 unit test offline (không gọi API).
- [`outputs/security_review_result.json`](outputs/security_review_result.json) & [`outputs/performance_review_result.json`](outputs/performance_review_result.json) — Kết quả rút gọn và kiểm chứng bằng chứng của 2 worker.
- [`log-delegation.md`](log-delegation.md) & [`run-result.json`](run-result.json) — Log và telemetry chạy thật.

## Kết quả chạy thật (`gemini-3.5-flash-lite`)

| Brief ID | Role | Trạng thái | Attempts | Turns | Tool calls | Tokens | Độ trễ | Hợp đồng | Bằng chứng | Độ phủ lỗi cài sẵn |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| `M02-SEC-01` | `security-reviewer` | **`accepted`** | **1** | 2 | 1 | 6,430 | 17.59s | **Đạt** | **`4/4`** | **`4/4`** |
| `M02-PERF-01` | `performance-reviewer` | **`accepted`** | **1** | 2 | 1 | 6,249 | 16.56s | **Đạt** | **`4/4`** | **`4/4`** |

> **Tóm tắt lần chạy (`m02-20261230-140719`):**
> - Cả 2 worker đều **`accepted` ngay Attempt 1**, đọc file nguồn thật bằng `read_file_lines`, bắt đủ **`4/4` lỗi cài sẵn** và đạt **`4/4` bằng chứng khớp nguyên văn** (không hallucination).
> - Tổng token cho cả 2 worker: **`12,679` (`in=9,768`, `out=2,911`)**, thời gian chạy: **`~35s`**.
> - Agent cha chỉ lưu telemetry rút gọn + JSON hợp đồng, **không lưu transcript đầy đủ**.

## Đối chiếu Tự kiểm `/roadmap` & DoD M5

| Tiêu chí | Bằng chứng |
|---|---|
| `c0`: Bản giao việc có mục tiêu, phạm vi, input, tool, output và điều kiện dừng | [`briefs/security_review.json`](briefs/security_review.json) và [`briefs/performance_review.json`](briefs/performance_review.json) chứa đầy đủ `objective`, `scope`, `out_of_scope`, `inputs` (SHA-256), `allowed_tools`, `output_format`, `effort_budget`, `stop_condition`, `acceptance_criteria`, `provenance_requirements`; kiểm tra tự động trong `contracts.validate_brief` |
| `c1`: Agent con trả kết quả kèm bằng chứng | [`outputs/security_review_result.json`](outputs/security_review_result.json) (`4/4` finding khớp nguyên văn) và [`outputs/performance_review_result.json`](outputs/performance_review_result.json) (`4/4` finding khớp nguyên văn); xác minh dòng/snippet tự động trong `contracts.verify_evidence` |
| DoD M5 mục 2 (`met-g5-02`) | Đầy đủ delegation briefs với scope/out-of-scope, least-privilege tools, output contract (`condensed_only: true`), budget (`max_turns`, `max_tokens`, `max_wall_seconds`, `max_retries=1`, `max_delegation_depth=1`) và bằng chứng xác minh thật |

## Cách chạy lại
```bash
# Kiểm thử offline (không cần API key)
python -B -m unittest -v test_m02.py

# Chạy thật với Gemini API
python -B chay_thu.py
```
