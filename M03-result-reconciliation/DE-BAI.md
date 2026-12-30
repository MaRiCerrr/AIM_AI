# Đề bài M03 · Result reconciliation (Hòa giải kết quả song song mâu thuẫn)

## Yêu cầu gốc từ lộ trình AIM (`/roadmap` · `item-26`)
- **Mô tả:** Gộp kết quả song song khi chúng mâu thuẫn. Bài mẫu: hai đề xuất API không khớp nhau.
- **Cần nộp:** Link hai kết quả mâu thuẫn, quyết định cuối và bằng chứng.
- **Tự kiểm trước khi nộp:**
  - `c0`: Có một người chịu trách nhiệm tích hợp.
  - `c1`: Mâu thuẫn được xử lý bằng test hoặc bằng chứng, có ghi lý do.

## Yêu cầu DoD M5 liên quan (`/dod?m=m5`)
- **Mục 3 (`M03`, `met-g5-03`):** `Reconciles conflicting outputs with evidence and logs decisions (M03).`
- **Kiến thức gốc M03:**
  - 3 loại xung đột:
    1. **Textual merge conflict:** hai agent cùng sửa cùng file và cùng section/endpoint.
    2. **Semantic conflict:** cả hai đề xuất đều parse/build hợp lệ độc lập nhưng hành vi khác nhau.
    3. **Factual disagreement:** hai agent đưa ra nhận định trái ngược về hệ thống hiện có.
  - 3 phương thức xử lý: **`test`**, **`evidence_quality`**, **`human_decision`** (có tên người quyết định rõ ràng).
  - Best practice: chỉ định **một người duy nhất chịu trách nhiệm tích hợp** (*single accountable integration owner*).
- **Rào chắn từ Evaluation gateway M5 & AG 14:**
  - Mọi proposal từ agent song song được coi là **untrusted input** (parse JSON chặt chẽ, kiểm tra schema).
  - Không gộp im lặng (silently merge away); **mọi mâu thuẫn đều được đưa ra mặt sáng** và lưu audit log.
  - Kết quả hợp nhất phải pass **bộ test dùng chung (`shared_tests.py`)**.

## Case study áp dụng
Đúng case study M03 (**hai đề xuất API không khớp nhau**):
- **Repo mục tiêu:** [`target_repo/booking_store.py`](target_repo/booking_store.py) và [`target_repo/api_contract_v0.json`](target_repo/api_contract_v0.json).
- **2 agent độc lập (chạy thật với `gemini-3.5-flash-lite`, cùng đọc full repo thật, KHÔNG mớm giá trị):**
  1. `M03-PROP-A` (`api-dx-designer`) — ưu tiên payload tối giản, dễ tích hợp cho frontend JS/TS mới.
  2. `M03-PROP-B` (`api-reliability-designer`) — ưu tiên chuẩn HTTP/RFC, an toàn đồng thời, tương thích ngược v0 và audit SLA.
- **Người chịu trách nhiệm tích hợp duy nhất:** `MaRiCerrr` (`Integration Lead (Single Accountable Owner)`).

## Definition of Done của bài
- [x] Bộ kiểm thử offline (`test_m03.py`) pass `9/9` (kiểm chứng đủ cả 3 loại xung đột `textual_merge`, `semantic`, `factual` và 3 phương thức `test`, `evidence_quality`, `human_decision`).
- [x] Chạy thật `chay_thu.py` với `gemini-3.5-flash-lite`: hai agent tự chọn phương án từ cùng repo thật, không giấu thông tin hay mớm giá trị.
- [x] Phát hiện và xử lý trung thực toàn bộ mâu thuẫn phát sinh thực tế, kèm bằng chứng nguồn/test và lý do.
- [x] Đặc tả hợp nhất `reconciled/final_api_spec.json` pass `7/7` bài test dùng chung (`shared_tests.py`, gồm test đồng thời 8 luồng).
- [x] `README.md` đối chiếu trung thực từng mục `c0`, `c1` và DoD M5 mục 3.
