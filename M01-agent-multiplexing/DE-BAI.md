# Đề bài M01 · Agent multiplexing

## Nguồn yêu cầu
- **Lộ trình AIM (`/roadmap`, `item-24`):**
  > Chạy 2 đến 4 phiên agent song song với ngữ cảnh tách biệt. Bài mẫu: test, tài liệu và review API cùng lúc.
  - **Cần nộp:** Link các branch của từng phiên, kèm kết quả sau khi gộp.
  - **Tự kiểm trước khi nộp:**
    - `c0`: Mỗi phiên có worktree hoặc branch riêng.
    - `c1`: Không có hai phiên cùng sửa một file.
- **DoD M5 mục 1 (`met-g5-01`):**
  > Runs 2–4 isolated parallel sessions without file collisions (M01).
- **DoD M5 mục 4 (chung) & Evaluation gateway:**
  > Shows the quality gain versus a single-agent baseline and the extra token cost. Integrated result passes shared tests; fan-out cap enforced in code; one accountable integration owner.

## Bài toán thực hành
Trên module dịch vụ đặt phòng mẫu [`api_service/booking_api.py`](api_service/booking_api.py) (5 hàm: `create_booking`, `get_booking`, `list_bookings`, `cancel_booking`, `check_availability`), điều phối **3 phiên agent song song cô lập**:

| Phiên | Branch riêng | File duy nhất được phép sửa | Ngân sách |
|---|---|---|---|
| `tests` | `m01/tests` | `outputs/test_booking_api.py` | `max_output_tokens=2048`, `timeout=90s` |
| `docs` | `m01/docs` | `outputs/API_DOCS.md` | `max_output_tokens=2048`, `timeout=90s` |
| `api-review` | `m01/api-review` | `outputs/API_REVIEW.md` | `max_output_tokens=2048`, `timeout=90s` |

## Kiến thức cốt lõi áp dụng
- **Ngữ cảnh tách biệt:** mỗi phiên chạy với 1 cửa sổ ngữ cảnh mới hoàn toàn (`messages_in_context = 1`).
- **Git worktree & branch riêng:** `orchestrator.py` tạo `git worktree add -b <branch>` cho từng phiên từ cùng `base_commit`.
- **Không chồng lấn file:** kiểm tra xác định trước khi chạy (`enforce_disjoint_ownership`), sau khi chạy (`verify_worktree_changes`), và đối chiếu chéo toàn bộ diff (`detect_file_collisions`).
- **Giới hạn fan-out cứng:** `enforce_fanout_cap` chỉ cho phép `2–4` phiên.
- **Điều phối viên (con người) & nhịp gộp (merge cadence):** gộp tuần tự bằng `git merge --no-ff` vào nhánh tích hợp `main`, chạy lại bộ chấm xác định (`graders.py`) sau mỗi đợt gộp.
- **Definition of Done (DoD) của bản gộp:**
  1. Không có xung đột file (`collisions == {}`, 3/3 merge `conflict: false`).
  2. Bộ unit test sinh ra chạy `python -B -m unittest` pass (`>= 6` ca test).
  3. Tài liệu API đủ 5 hàm, 5 mã trạng thái (`200/201/400/404/409`), `VALID_ROOMS` và ví dụ code.
  4. Review API có bằng chứng cụ thể, nhãn mức độ và phát hiện tối thiểu 3/5 nhóm lỗi đã cài sẵn.
