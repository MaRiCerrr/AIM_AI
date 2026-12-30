# M03 · Result reconciliation (Hòa giải kết quả song song mâu thuẫn)

Triển khai quy trình **Result reconciliation** đúng theo case study M03: **hai đề xuất API không khớp nhau** trên dịch vụ đặt phòng BookRoom ([`target_repo/booking_store.py`](target_repo/booking_store.py) & [`target_repo/api_contract_v0.json`](target_repo/api_contract_v0.json)). Hai agent độc lập (`api-dx-designer` và `api-reliability-designer`) chạy với ngữ cảnh cô lập tự nhiên (không mớm giá trị trường) và cùng nhắm `POST /api/v1/bookings` trong [`integrated_api.py`](integrated_api.py). Một **Integration Owner duy nhất** (`MaRiCerrr`) sinh [`reconciled/merge_conflict.diff`](reconciled/merge_conflict.diff), chạy bộ hòa giải xác định, ghi audit log kèm lý do/bằng chứng, và kiểm chứng bằng **`8/8` shared tests** (gồm kiểm thử đồng thời 8 luồng và `GET /api/v1/bookings` cursor pagination).

## Cấu trúc thư mục
- [`DE-BAI.md`](DE-BAI.md) — Yêu cầu lộ trình (`/roadmap` · `item-26`), DoD M5 mục 3 (`met-g5-03`) và rào chắn gateway M5.
- [`target_repo/`](target_repo/) — Mã nguồn & hợp đồng v0 dùng làm nguồn sự thật (`booking_store.py`, `api_contract_v0.json`).
- [`proposals/agent_a_proposal.json`](proposals/agent_a_proposal.json) — Đề xuất A (`M03-PROP-A`, `api-dx-designer`).
- [`proposals/agent_b_proposal.json`](proposals/agent_b_proposal.json) — Đề xuất B (`M03-PROP-B`, `api-reliability-designer`).
- [`reconciled/merge_conflict.diff`](reconciled/merge_conflict.diff) — File diff chuẩn git (`<<<<<<<` / `=======` / `>>>>>>>`) cho điểm chạm `integrated_api.py::POST /api/v1/bookings`.
- [`reconciled/conflicts.json`](reconciled/conflicts.json) — Danh sách các mâu thuẫn thực tế phát sinh (không gộp im lặng).
- [`reconciled/decision_log.json`](reconciled/decision_log.json) — Nhật ký quyết định có owner, phương thức xử lý, lý do và bằng chứng.
- [`reconciled/final_api_spec.json`](reconciled/final_api_spec.json) — Đặc tả API cuối cùng đã ký bởi Integration Owner duy nhất.
- [`reconciled/INTEGRATION_DECISION.md`](reconciled/INTEGRATION_DECISION.md) — Báo cáo hòa giải chi tiết (bảng quyết định, bằng chứng, kết quả shared tests).
- [`contracts.py`](contracts.py) — Validator untrusted input cho proposal và ràng buộc 1 integration owner cho decision log.
- [`evidence_runner.py`](evidence_runner.py) — Source probe xác định trên `booking_store.py`/`api_contract_v0.json` (đọc đúng dòng & snippet thật) và 2 behavioral probe.
- [`reconciler.py`](reconciler.py) — Bộ phát hiện & hòa giải 3 loại xung đột (`textual_merge`, `semantic`, `factual`), chặn nhiều integration owner, giữ bất biến repo.
- [`integrated_api.py`](integrated_api.py) — API handler thực thi trực tiếp từ `final_api_spec.json` (`POST`, `DELETE`, `GET list_bookings` hỗ trợ `cursor`/`offset`).
- [`shared_tests.py`](shared_tests.py) — 8 bài kiểm thử tích hợp dùng chung sau hợp nhất (có test đồng thời 8 luồng và cursor pagination).
- [`gemini.py`](gemini.py) — Wrapper Gemini Interactions API (`gemini-3.5-flash-lite`, `store: false`).
- [`chay_thu.py`](chay_thu.py) — Script chạy thật end-to-end.
- [`test_m03.py`](test_m03.py) — 9 unit test offline (kiểm chứng đủ 3 loại xung đột `textual_merge`, `semantic`, `factual` và 3 cơ chế `test`, `evidence_quality`, `human_decision`).
- [`log-reconciliation.md`](log-reconciliation.md) & [`run-result.json`](run-result.json) — Telemetry và log lần chạy thật.

## Kết quả chạy thật (`m03-20261230-142247`, `gemini-3.5-flash-lite`)

| Chỉ số | Giá trị |
|---|---|
| Integration Owner (duy nhất) | `MaRiCerrr` (`Integration Lead (Single Accountable Owner)`) |
| Agent A (`M03-PROP-A`, `api-dx-designer`) | Attempt 1, `1,168` token, `1.99s` |
| Agent B (`M03-PROP-B`, `api-reliability-designer`) | Attempt 1, `2,357` token, `1.80s` |
| Tổng token | **`3,525`** |
| Mâu thuẫn tự phát sinh | **`2`** (`textual_merge=1`, `semantic=1`, `factual=0`) |
| Chi tiết mâu thuẫn | `TXT-01` (`integrated_api.py::POST /api/v1/bookings`), `SEM-02` (`error_envelope`: `simple_message` vs `rfc7807`) |
| Cách xử lý (live run) | `human_decision=2` (`MaRiCerrr`, vì cả 2 agent tự thống nhất đúng các giá trị kỹ thuật/contract v0) |
| Shared tests sau hợp nhất | **`8/8` (`all_passed=True`)** — gồm `concurrent_double_booking_prevented` (`201=1, 409=7`) và `pagination_cursor_works` |

> **Ghi chú trung thực:** Trong lần chạy thật không mớm giá trị này, cả 2 agent tự đồng thuận đúng trên các trường kỹ thuật và `factual_claims`, chỉ khác nhau ở `error_envelope` (`simple_message` vs `rfc7807`) và va chạm section (`TXT-01`). Toàn bộ các nhánh `factual disagreement`, `evidence_quality` và `test`-based resolution được kiểm thử xác định trong [`test_m03.py`](test_m03.py) (`9/9` pass).

## Đối chiếu Tự kiểm `/roadmap` & DoD M5

| Tiêu chí | Bằng chứng |
|---|---|
| `c0`: Có một người chịu trách nhiệm tích hợp | `MaRiCerrr` được gán duy nhất trong [`reconciled/decision_log.json`](reconciled/decision_log.json) và [`reconciled/final_api_spec.json`](reconciled/final_api_spec.json); `contracts.validate_decision_log` và `reconciler.reconcile_proposals` từ chối nếu có >1 owner |
| `c1`: Mâu thuẫn được xử lý bằng test hoặc bằng chứng, có ghi lý do | Live run có [`reconciled/merge_conflict.diff`](reconciled/merge_conflict.diff), [`reconciled/INTEGRATION_DECISION.md`](reconciled/INTEGRATION_DECISION.md) ghi rõ lý do & quyết định, pass **`8/8`** [`shared_tests.py`](shared_tests.py); [`test_m03.py`](test_m03.py) (`9/9`) chứng minh thêm xử lý `factual` và `test` |
| DoD M5 mục 3 (`met-g5-03`) | Phát hiện mâu thuẫn thật không gộp im lặng, sinh conflict diff chuẩn git, ghi decision log đầy đủ và kiểm chứng bằng 8 shared tests |

## Cách chạy lại
```bash
# Kiểm thử offline (không cần API key)
python -B -m unittest -v test_m03.py

# Chạy thật với Gemini API
python -B chay_thu.py
```
