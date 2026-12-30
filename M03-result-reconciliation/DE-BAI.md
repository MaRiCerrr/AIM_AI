# Đề bài M03 · Result reconciliation (Hòa giải kết quả song song mâu thuẫn)

## Yêu cầu gốc từ lộ trình AIM (`/roadmap` · `item-26`)
- **Mô tả:** Gộp kết quả song song khi chúng mâu thuẫn. Bài mẫu: hai đề xuất API không khớp nhau.
- **Cần nộp:** Link hai kết quả mâu thuẫn, quyết định cuối và bằng chứng.
- **Tự kiểm trước khi nộp:**
  - `c0`: Có một người chịu trách nhiệm tích hợp.
  - `c1`: Mâu thuẫn được xử lý bằng test hoặc bằng chứng, có ghi lý do.

## Yêu cầu DoD M5 liên quan (`/dod?m=m5`)
- **Mục 3 (`M03`, `met-g5-03`):** `Reconciles conflicting outputs with evidence and logs decisions (M03).`
- **Các sửa đổi theo phản hồi mentor (`Trần Hải Tân`):**
  1. `detect_conflicts()` chỉ báo `TXT-01` (`textual_merge`) khi nội dung `endpoint` hoặc `api_spec` thực sự khác nhau (hai proposal giống hệt nhau trả `0` xung đột).
  2. Chạy `shared_tests.py` độc lập trên từng proposal và **A/B test từng trường semantic đang xung đột** trước khi fallback sang `evidence_quality` hoặc `human_decision`.
  3. Không ghi sai rằng `simple_message` "pass kỹ thuật": A/B test ghi rõ `rfc7807` đạt `8/8`, `simple_message` đạt `7/8` (fail `overlap_returns_409_rfc7807`).
  4. Bổ sung thực thi thật `interval_mode='closed'` trong `integrated_api.py` và chạy ca mâu thuẫn hành vi thực tế (`facilities-ops-designer` vs `mobile-platform-designer`) để **`test`** thực sự quyết định.

## Case study áp dụng
- **Repo mục tiêu:** [`target_repo/booking_store.py`](target_repo/booking_store.py) và [`target_repo/api_contract_v0.json`](target_repo/api_contract_v0.json).
- **2 agent độc lập (chạy thật với `gemini-3.5-flash-lite`, cùng đọc full repo thật):**
  1. `M03-PROP-A` (`facilities-ops-designer`) — ưu tiên kiểm soát chặt khi trùng khóa idempotency và thông báo lỗi ngắn gọn cho màn hình phòng họp.
  2. `M03-PROP-B` (`mobile-platform-designer`) — ưu tiên tối đa hóa hiệu suất phòng họp, retry di động an toàn và chuẩn RFC 7807.
- **Người chịu trách nhiệm tích hợp duy nhất:** `MaRiCerrr` (`Integration Lead (Single Accountable Owner)`).

## Definition of Done của bài
- [x] Bộ kiểm thử offline (`test_m03.py`) pass `11/11` (gồm test hai proposal giống nhau trả `0` xung đột và test A/B resolution bằng `test`).
- [x] Chạy thật `chay_thu.py` với `gemini-3.5-flash-lite` (`m03-20261230-160711`): Proposal A đạt `6/8`, Proposal B đạt `8/8`.
- [x] 2 mâu thuẫn hành vi thực tế (`error_envelope`, `idempotent_replay_status`) được xử lý trực tiếp bằng A/B **`test`** trên `shared_tests.py`.
- [x] Đặc tả hợp nhất `reconciled/final_api_spec.json` pass `8/8` bài test dùng chung (`shared_tests.py`, gồm test đồng thời 8 luồng và cursor pagination).
- [x] `README.md` và `INTEGRATION_DECISION.md` chỉ giữ duy nhất kết quả lần chạy mới nhất.
