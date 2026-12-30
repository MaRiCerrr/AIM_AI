# Log giao việc theo hợp đồng — M02 · Delegation contracts

- **Thời điểm chạy:** `2026-12-30T14:07:53`
- **Run ID:** `m02-20261230-140719`
- **Model:** `gemini-3.5-flash-lite`
- **Topology:** `supervisor -> 2 isolated bounded workers (security-reviewer, performance-reviewer)` (`delegation_depth_cap = 1`)
- **Tổng token (2 worker rút gọn):** `12679` (`in=9768`, `out=2911`)

## Bảng tổng hợp kết quả theo hợp đồng

| Brief ID | Role | Trạng thái | Attempts | Turns | Tool calls | Tokens | Độ trễ | Hợp đồng | Bằng chứng | Độ phủ lỗi cài sẵn |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| `M02-SEC-01` | `security-reviewer` | `accepted` | 1 | 2 | 1 | 6430 | 17.59s | Đạt | `4/4` | `4/4` |
| `M02-PERF-01` | `performance-reviewer` | `accepted` | 1 | 2 | 1 | 6249 | 16.56s | Đạt | `4/4` | `4/4` |

## M02-SEC-01 · `security-reviewer`
- **Trạng thái tích hợp:** `accepted` (`brief_valid=True`)
- **File kết quả rút gọn:** [`outputs/security_review_result.json`](outputs/security_review_result.json)
- **Chi tiết các lần chạy (idempotent, không lưu full transcript):**
  - Attempt 1 (`m02-20261230-140719:M02-SEC-01:attempt-1`): turns=2, tool_calls=1 (read_file_lines), tokens=6430, latency=17.59s, stop_reason=`completed_within_budget`, contract_ok=True, evidence_ok=True
- **Xác minh bằng chứng nguyên văn (hallucination guard):**
  - `SEC-01` (`target_service/search_service.py:25-27`): **Đạt** — khớp nguyên văn với file nguồn
  - `SEC-02` (`target_service/search_service.py:30-35`): **Đạt** — khớp nguyên văn với file nguồn
  - `SEC-03` (`target_service/search_service.py:38-49`): **Đạt** — khớp nguyên văn với file nguồn
  - `SEC-04` (`target_service/search_service.py:14-20`): **Đạt** — khớp nguyên văn với file nguồn
- **Lỗi cài sẵn:** bắt đủ `4/4`.

## M02-PERF-01 · `performance-reviewer`
- **Trạng thái tích hợp:** `accepted` (`brief_valid=True`)
- **File kết quả rút gọn:** [`outputs/performance_review_result.json`](outputs/performance_review_result.json)
- **Chi tiết các lần chạy (idempotent, không lưu full transcript):**
  - Attempt 1 (`m02-20261230-140719:M02-PERF-01:attempt-1`): turns=2, tool_calls=1 (read_file_lines), tokens=6249, latency=16.56s, stop_reason=`completed_within_budget`, contract_ok=True, evidence_ok=True
- **Xác minh bằng chứng nguyên văn (hallucination guard):**
  - `PERF-01` (`target_service/search_service.py:57-61`): **Đạt** — khớp nguyên văn với file nguồn
  - `PERF-02` (`target_service/search_service.py:74-74`): **Đạt** — khớp nguyên văn với file nguồn
  - `PERF-03` (`target_service/search_service.py:78-78`): **Đạt** — khớp nguyên văn với file nguồn
  - `PERF-04` (`target_service/search_service.py:88-90`): **Đạt** — khớp nguyên văn với file nguồn
- **Lỗi cài sẵn:** bắt đủ `4/4`.
