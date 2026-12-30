# M01 · Agent multiplexing (Chạy 3 phiên agent song song cô lập)

Triển khai quy trình **Agent multiplexing** đúng theo bài mẫu M01: chạy đồng thời 3 phiên **Viết unit test**, **Viết tài liệu API**, và **Review API** trên dịch vụ đặt phòng mẫu [`api_service/booking_api.py`](api_service/booking_api.py). Mỗi phiên chạy trên **ngữ cảnh tách biệt**, **git worktree và branch riêng**, bị khóa quyền sở hữu file rời nhau, rồi được gộp tuần tự vào `main` và kiểm chứng bằng bộ chấm xác định.

## Cấu trúc thư mục
- [`DE-BAI.md`](DE-BAI.md) — Yêu cầu gốc từ lộ trình & DoD M5, quy tắc nhịp gộp và Definition of Done.
- [`api_service/booking_api.py`](api_service/booking_api.py) — API đặt phòng mẫu (5 hàm, cài sẵn 5 vấn đề logic/validate/chuyển trạng thái/tham chiếu/không nhất quán).
- [`session_specs.py`](session_specs.py) — Khai báo 3 phiên cô lập (`m01/tests`, `m01/docs`, `m01/api-review`) và quyền sở hữu file rời nhau.
- [`collision_guard.py`](collision_guard.py) — Kiểm soát xác định: giới hạn fan-out (`2–4`), chống trùng branch/file sở hữu, chặn sửa ngoài phạm vi, phát hiện giao nhau diff.
- [`graders.py`](graders.py) — Bộ chấm xác định cho unit test (`unittest`), tài liệu API, và báo cáo review.
- [`orchestrator.py`](orchestrator.py) — Tạo `git worktree` thật cho từng phiên, chạy song song bằng `ThreadPoolExecutor`, gộp tuần tự `--no-ff` và chạy baseline 1 agent để đối chứng.
- [`gemini.py`](gemini.py) — Wrapper gọi Gemini Interactions API (`step_list`, `store: false`, đọc key từ env hoặc `../P01-ac-extraction/.env`).
- [`chay_thu.py`](chay_thu.py) — Script chạy thật (3 phiên song song + baseline 1 agent tuần tự).
- [`test_m01.py`](test_m01.py) — 10 unit test offline (không cần gọi API).
- [`outputs/test_booking_api.py`](outputs/test_booking_api.py) — Kết quả từ branch `m01/tests`.
- [`outputs/API_DOCS.md`](outputs/API_DOCS.md) — Kết quả từ branch `m01/docs`.
- [`outputs/API_REVIEW.md`](outputs/API_REVIEW.md) — Kết quả từ branch `m01/api-review`.
- [`baseline_outputs/`](baseline_outputs/) — Bản đầu ra của baseline 1 agent chạy tuần tự để đối chứng minh bạch.
- [`log-multiplexing.md`](log-multiplexing.md) & [`run-result.json`](run-result.json) — Log và số liệu chạy thật.

## Kết quả chạy thật (`gemini-3.5-flash-lite`)

| Chỉ số | 3 phiên song song (M01) | Baseline 1 agent tuần tự | Chênh lệch |
|---|---:|---:|---|
| Số phiên / ngữ cảnh | 3 phiên cô lập (`1` msg/phiên) | 1 phiên chung (`1 → 3 → 5` msg) | — |
| Xung đột file | **0** | N/A | — |
| Input tokens | 3,535 | 8,907 | **-5,372** |
| Output tokens | 4,195 | 4,652 | -457 |
| Total tokens | **7,730** | **13,559** | **-5,829 (`0.57x`)** |
| Thời gian tường (wall) | 20.62s | 18.52s | +2.10s |
| Tổng độ trễ model | 24.65s (`max=9.36s`) | 18.18s | — |
| Unit test (deterministic) | Đạt (**9/9 test**) | Đạt (9/9 test) | — |
| Tài liệu API | **8.0/8** | 8.0/8 | — |
| Review API (lỗi bắt được) | **4/5** | 4/5 | Ngang bằng |

> **Phân tích trung thực:**
> - Phiên song song cô lập đạt **chất lượng tương đương** baseline (`9/9` test, `8.0/8` docs, `4/5` lỗi review) nhưng tiết kiệm **43% tổng token (`0.57x`, giảm 5,829 token)** vì mỗi phiên bắt đầu từ ngữ cảnh sạch thay vì mang theo toàn bộ output của các lượt trước (`1 → 3 → 5` tin nhắn).
> - Cả 2 cách đều bắt được `4/5` lỗi đã cài sẵn (`missing_validation`, `cancel_transition`, `mutable_reference`, `room_validation_inconsistency`) và đều **bỏ sót** `boundary_overlap` (`<=`/`>=` trong `_has_conflict`). Bộ chấm `graders.py` đã siết regex để không chấm dương tính giả.
> - Trong lần chạy này, thời gian tường bản song song (`20.62s`) nhỉnh hơn baseline (`18.52s`) **do khóa giãn nhịp `GAP_SECONDS=4.5s`** tránh HTTP 429 trên gói miễn phí. Với API có quota song song đầy đủ, `wall_s` sẽ tiến gần `max(latency) = 9.36s`.

## Đối chiếu Tự kiểm `/roadmap` & DoD M5

| Tiêu chí | Bằng chứng |
|---|---|
| `c0`: Mỗi phiên có worktree hoặc branch riêng | `orchestrator.py` gọi `git worktree add -b m01/<id>`; kết quả 3 branch tách biệt (`m01/tests`, `m01/docs`, `m01/api-review`) trong `run-result.json` và `log-multiplexing.md` |
| `c1`: Không có hai phiên cùng sửa một file | `collision_guard.py` + kết quả `collisions: {}`, 3/3 lệnh `git merge --no-ff` không xung đột |
| DoD M5 mục 1 (`met-g5-01`) | Chạy 3 phiên song song cô lập (giới hạn cứng `2–4`), không va chạm file, bản gộp pass 100% kiểm tra xác định |
| DoD M5 mục 4 *(chung)* | Đã đo và so sánh với baseline 1 agent tuần tự (`7,730` vs `13,559` token; chất lượng `9/9` test, `8.0/8` docs, `4/5` review; lưu đủ cả `baseline_outputs/`) |

## Cách chạy lại
```bash
# Kiểm thử offline (không tốn API key)
python -B -m unittest -v test_m01.py

# Chạy thật với Gemini API
python -B chay_thu.py
```
