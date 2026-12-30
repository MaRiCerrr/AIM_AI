# Đề bài M02 · Delegation contracts (Hợp đồng giao việc giữa agent cha và agent con)

## Yêu cầu gốc từ lộ trình AIM (`/roadmap` · `item-25`)
- **Mô tả:** Giao việc bằng một bản mô tả đủ để agent con tự làm.
- **Cần nộp:** Link bản giao việc và kết quả agent con trả về.
- **Tự kiểm trước khi nộp:**
  - `c0`: Bản giao việc có mục tiêu, phạm vi, input, tool, output và điều kiện dừng.
  - `c1`: Agent con trả kết quả kèm bằng chứng.

## Yêu cầu DoD M5 liên quan (`/dod?m=m5`)
- **Mục 2 (`M02`, `met-g5-02`):** `Writes delegation briefs with scope, tools, output contract and budget (M02).`
- **Lưu ý tích hợp kiến trúc từ M5:**
  - **AG 13 (topology):** Chọn mô hình **supervisor → 2 worker chuyên biệt** (độ sâu ủy quyền cứng `delegation_depth_cap = 1`). Worker không được phép ủy quyền ngược lại cho agent cha hay tạo worker con. Bội số token dự kiến so với 1 phiên chung là `~0.6x–1.2x` (ngữ cảnh mỗi worker nhỏ, trả kết quả rút gọn thay vì transcript đầy đủ).
  - **AG 14 (untrusted input):** Mọi output do worker trả về đều được agent cha coi là **dữ liệu không đáng tin cậy** — phải parse JSON nghiêm ngặt, kiểm tra schema hợp đồng, và đối chiếu bằng chứng từng dòng trực tiếp trên file nguồn trước khi chấp nhận.

## Case study áp dụng
Đúng case study trong kiến thức gốc M02 (**tách riêng review bảo mật và review hiệu năng**):
- **File mục tiêu:** [`target_service/search_service.py`](target_service/search_service.py) (cài sẵn 4 lỗi bảo mật `SEC-01..04` và 4 lỗi hiệu năng `PERF-01..04`).
- **2 bản giao việc độc lập (Delegation Briefs):**
  1. [`briefs/security_review.json`](briefs/security_review.json) — chuyên trách bảo mật (SQL injection, path traversal, command injection, secret/auth).
  2. [`briefs/performance_review.json`](briefs/performance_review.json) — chuyên trách hiệu năng (N+1 query, đọc toàn bộ file vào RAM, biên dịch regex trong vòng lặp nóng, tìm kiếm `O(n^2)`).

## Rào chắn bắt buộc trong code (Evaluation gateway M5)
1. **Contract validation trước khi giao việc (`contracts.py`):** Chặn thiếu trường (`objective`, `scope`, `out_of_scope`, `inputs`, `allowed_tools`, `output_format`, `effort_budget`, `stop_condition`, `acceptance_criteria`), chặn tool cấm (`delegate_task`, `write_file`, `run_command`), kiểm tra khớp SHA-256 của file input.
2. **Infinite-loop guard:** `delegation_depth_cap = 1`, `max_turns`, `max_wall_seconds`, `max_tokens`.
3. **Hallucination guard (Evidence verifier):** Xác minh từng finding dựa trên `file`, `line_start`, `line_end`, `snippet` đối chiếu nguyên văn với file nguồn thật. Claim không khớp bằng chứng bị đánh dấu `rejected` (`verified: false`).
4. **Max-retries policy:** Worker fail hợp đồng hoặc fail bằng chứng được retry **tối đa 1 lần** kèm bản giao việc tinh chỉnh nêu rõ lỗi cần sửa; nếu vẫn fail thì trả `status = "escalated"`.
5. **Condensed return:** Worker chỉ trả về JSON kết quả rút gọn theo hợp đồng, **không** đẩy toàn bộ transcript vào ngữ cảnh agent cha.

## Definition of Done của bài
- [x] Bộ brief JSON đầy đủ mọi trường bắt buộc và hash SHA-256 khớp file nguồn.
- [x] Bộ kiểm thử offline (`test_m02.py`) pass 100% trước khi gọi live API.
- [x] Chạy thật với `gemini-3.5-flash-lite` cho cả 2 worker độc lập.
- [x] Lưu kết quả rút gọn kèm bằng chứng đã xác minh trong `outputs/`, log tổng hợp trong `log-delegation.md`, số liệu trong `run-result.json`.
- [x] `README.md` đối chiếu trung thực kết quả và từng tiêu chí `c0`, `c1`, DoD M5 mục 2.
