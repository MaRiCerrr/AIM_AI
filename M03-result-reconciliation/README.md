# M03 · Result reconciliation (Hòa giải kết quả song song mâu thuẫn)

Triển khai quy trình **Result reconciliation** cho bài mẫu **hai đề xuất API không khớp nhau** trên dịch vụ đặt phòng BookRoom ([`target_repo/booking_store.py`](target_repo/booking_store.py) & [`target_repo/api_contract_v0.json`](target_repo/api_contract_v0.json)). Hai agent độc lập (`facilities-ops-designer` và `mobile-platform-designer`) **đều đọc toàn bộ cùng repo thật** với hai ưu tiên nghiệp vụ cạnh tranh nhau trên `POST /api/v1/bookings` ([`integrated_api.py`](integrated_api.py)). Một **Integration Owner duy nhất** (`MaRiCerrr`) sinh [`reconciled/merge_conflict.diff`](reconciled/merge_conflict.diff), chạy **A/B test thật trên `shared_tests.py`** để chọn từng hành vi xung đột, ghi audit log kèm điểm test và bằng chứng, và kiểm chứng bản hợp nhất đạt **`8/8`**.

## Cấu trúc thư mục
- [`DE-BAI.md`](DE-BAI.md) — Yêu cầu lộ trình (`/roadmap` · `item-26`), DoD M5 mục 3 (`met-g5-03`) và các điểm đã sửa theo góp ý mentor.
- [`target_repo/`](target_repo/) — Mã nguồn & hợp đồng v0 dùng làm nguồn sự thật (`booking_store.py`, `api_contract_v0.json`).
- [`proposals/agent_a_proposal.json`](proposals/agent_a_proposal.json) — Đề xuất A (`M03-PROP-A`, `facilities-ops-designer`).
- [`proposals/agent_b_proposal.json`](proposals/agent_b_proposal.json) — Đề xuất B (`M03-PROP-B`, `mobile-platform-designer`).
- [`reconciled/merge_conflict.diff`](reconciled/merge_conflict.diff) — File diff chuẩn git (`<<<<<<<` / `=======` / `>>>>>>>`) cho điểm chạm `integrated_api.py::POST /api/v1/bookings`.
- [`reconciled/conflicts.json`](reconciled/conflicts.json) — Danh sách mâu thuẫn thực tế phát hiện được (không tạo `TXT-01` giả nếu 2 đề xuất giống nhau).
- [`reconciled/decision_log.json`](reconciled/decision_log.json) — Nhật ký quyết định có owner, điểm test từng proposal, A/B test evidence, lý do.
- [`reconciled/final_api_spec.json`](reconciled/final_api_spec.json) — Đặc tả API cuối cùng đã ký bởi Integration Owner duy nhất.
- [`reconciled/INTEGRATION_DECISION.md`](reconciled/INTEGRATION_DECISION.md) — Báo cáo hòa giải chi tiết lần chạy mới nhất.
- [`contracts.py`](contracts.py) — Validator untrusted input cho proposal và ràng buộc 1 integration owner cho decision log.
- [`evidence_runner.py`](evidence_runner.py) — Source probe xác định trên `booking_store.py`/`api_contract_v0.json` (đọc đúng dòng & snippet thật).
- [`reconciler.py`](reconciler.py) — Phát hiện 3 loại xung đột, chạy `shared_tests.py` độc lập cho A/B, A/B test từng trường semantic xung đột trước khi fallback sang `evidence_quality` / `human_decision`.
- [`integrated_api.py`](integrated_api.py) — API handler thực thi trực tiếp từ `final_api_spec.json` (`POST` hỗ trợ cả `half_open` & `closed`, `DELETE`, `GET list_bookings` hỗ trợ `cursor`/`offset`).
- [`shared_tests.py`](shared_tests.py) — 8 bài kiểm thử tích hợp dùng chung (có test đồng thời 8 luồng và cursor pagination).
- [`gemini.py`](gemini.py) — Wrapper Gemini Interactions API (`gemini-3.5-flash-lite`, `store: false`).
- [`chay_thu.py`](chay_thu.py) — Script chạy thật end-to-end.
- [`test_m03.py`](test_m03.py) — 11 unit test offline (gồm kiểm chứng 2 proposal giống nhau trả `0` xung đột và A/B resolution bằng `test`).
- [`log-reconciliation.md`](log-reconciliation.md) & [`run-result.json`](run-result.json) — Telemetry và log lần chạy mới nhất.

## Kết quả chạy thật (`m03-20261230-160711`, `gemini-3.5-flash-lite`)

| Chỉ số | Giá trị |
|---|---|
| Integration Owner (duy nhất) | `MaRiCerrr` (`Integration Lead (Single Accountable Owner)`) |
| Agent A (`M03-PROP-A`, `facilities-ops-designer`) | Attempt 1, `2,416` token, `6.30s` — **`shared_tests` độc lập: `6/8`** (fail: `idempotent_replay_returns_200_same_id`, `overlap_returns_409_rfc7807`) |
| Agent B (`M03-PROP-B`, `mobile-platform-designer`) | Attempt 1, `2,429` token, `1.84s` — **`shared_tests` độc lập: `8/8`** |
| Tổng token | **`4,845`** (`in=4,108`, `out=737`) |
| Mâu thuẫn thực tế | **`3`** (`textual_merge=1`, `semantic=2`, `factual=0`) |
| Phương thức xử lý | **`test=2`**, `evidence_quality=0`, `human_decision=1` |
| Chi tiết hòa giải bằng test | `SEM-02` (`error_envelope`: `rfc7807` `8/8` vs `simple_message` `7/8`); `SEM-03` (`idempotent_replay_status`: `200` `8/8` vs `409` `7/8`) |
| Shared tests sau hợp nhất | **`8/8` (`all_passed=True`)** — gồm `concurrent_double_booking_prevented` (`201=1, 409=7`) và `pagination_cursor_works` |

## Đối chiếu Tự kiểm `/roadmap` & DoD M5

| Tiêu chí | Bằng chứng |
|---|---|
| `c0`: Có một người chịu trách nhiệm tích hợp | `MaRiCerrr` được gán duy nhất trong [`reconciled/decision_log.json`](reconciled/decision_log.json) và [`reconciled/final_api_spec.json`](reconciled/final_api_spec.json); code từ chối nếu có >1 owner |
| `c1`: Mâu thuẫn được xử lý bằng test hoặc bằng chứng, có ghi lý do | `SEM-02` (`error_envelope`) và `SEM-03` (`idempotent_replay_status`) được xử lý trực tiếp bằng A/B **`test`** (`shared_tests.py`: `8/8` vs `7/8`) kèm tên test fail trong [`reconciled/INTEGRATION_DECISION.md`](reconciled/INTEGRATION_DECISION.md); `TXT-01` chỉ phát sinh khi nội dung khác nhau và hợp nhất qua canonical spec duy nhất |
| DoD M5 mục 3 (`met-g5-03`) | Chạy A/B test thật để hòa giải mâu thuẫn hành vi, sinh `merge_conflict.diff`, ghi `decision_log.json` trung thực (không khẳng định sai) và pass `8/8` `shared_tests.py` + `11/11` `test_m03.py` |

## Cách chạy lại
```bash
# Kiểm thử offline (không cần API key)
python -B -m unittest -v test_m03.py

# Chạy thật với Gemini API
python -B chay_thu.py
```
