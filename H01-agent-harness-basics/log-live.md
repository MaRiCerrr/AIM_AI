# Log chạy LIVE với Gemini API (H01 — 3 kịch bản)

- **Model:** `gemini-3.5-flash-lite`
- **Skills metadata nạp từ đĩa:** `ci-triage`
- **Tổng token (3 kịch bản):** 1431
- **Tổng chi phí ước lượng (USD):** `0.000716`
- **Checkpoint kịch bản 1:** `checkpoint-live.json`
- **Trace JSONL:** `trace-live.jsonl`

| Kịch bản | Trạng thái dừng | Số lượt | Token | Chi phí (USD) | Tool đã thực thi | Kết quả / Lý do |
|---|---|---:|---:|---:|---|---|
| 1. Happy path (`read_log` → `end_turn`) | `end_turn` | 2 | 766 | 0.000383 | read_log | Lỗi CI xảy ra do KeyError: 'room_id' tại dòng 42 của booking_service.py, dẫn đến test_create trả về mã lỗi 500 thay vì 200. |
| 2. Deny (`delete_issue`) | `denied` | 1 | 319 | 0.000160 | *(không chạy)* | Harness từ chối 'delete_issue': Tool 'delete_issue' khớp danh sách deny |
| 3. Ask / HITL (`add_comment`) | `approval_required` | 1 | 346 | 0.000173 | *(không chạy)* | Cần người duyệt trước khi chạy 'add_comment'. |

## Kết luận kịch bản 1 từ model

> Lỗi CI xảy ra do KeyError: 'room_id' tại dòng 42 của booking_service.py, dẫn đến test_create trả về mã lỗi 500 thay vì 200.
