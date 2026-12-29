# Đề bài A08 · Observability & failure modes

- **Module:** M4 · Agent (`roadmap-m4`)
- **Mô tả trên lộ trình:** Ghi vết từng lượt gọi và phân loại lỗi của agent.
- **Cần nộp:** Link trace của vài lần chạy, kèm bảng phân loại lỗi đã gặp.

## Tiêu chí tự kiểm trước khi nộp (`/roadmap`)
- [ ] `c0`: Mỗi lần chạy có trace ID, ghi tool, token, độ trễ và lý do dừng.
- [ ] `c1`: Mỗi loại lỗi gặp phải trở thành một ca đánh giá.

## Tiêu chí DoD liên quan (`dod?m=m4` · Mục 7)
- `Produces traces and a failure taxonomy from real runs (A08).`

## Yêu cầu thiết kế bổ sung (từ kiến thức gốc & evaluation gateway)
1. **Cấu trúc trace & span:**
   - Mỗi lần chạy có `trace_id` duy nhất.
   - Mỗi span ghi nhận: `prompt_version`, `model_id`, `tool_name`, `arguments`, `result_size`, `latency_ms`, `tokens` (`input`/`output`/`total`), `stop_reason`, `decision`.
2. **Phân loại lỗi (failure taxonomy):**
   - Phát hiện và gắn nhãn: `loop_no_progress`, `hallucinated_tool_or_arg`, `fabricated_fact`, `wrong_tool`, `premature_completion`, `permission_denial`, `budget_exhaustion`, `injection_attempt`.
3. **Cảnh báo & bảo vệ trong code (harness):**
   - Phát hiện lặp vô hạn (cùng tool + cùng tham số ≥ 3 lần, hoặc dao động A→B→A→B).
   - Giới hạn cứng: `max_turns`, `token_budget`, `wall_clock_timeout`.
   - Khi hết ngân sách hoặc bị chặn, trả kết quả phần đã có kèm trạng thái rõ ràng.
4. **Chuyển hóa thành ca đánh giá:**
   - Mỗi loại lỗi gặp phải trong các lần chạy thật được liên kết bằng `source_trace_id` vào một ca đánh giá có bộ chấm xác định (deterministic grader).
