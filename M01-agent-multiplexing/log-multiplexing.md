# Log chạy thật M01 · Agent multiplexing

- **Thời điểm chạy:** `2026-12-30T13:34:33`
- **Model:** `gemini-3.5-flash-lite` (Interactions API, `store: false`)
- **Số phiên song song:** `3` (giới hạn cứng `2–4`)
- **Xung đột file giữa các phiên:** `0` (`{}`)

## 1. Các phiên song song & git branch cô lập

| Phiên | Branch | File duy nhất được sửa | Input tokens | Output tokens | Total tokens | Model latency (s) | Wall (s) |
|---|---|---|---:|---:|---:|---:|---:|
| `tests` (Viết unit test) | `m01/tests` | `outputs/test_booking_api.py` | 1259 | 1405 | 2664 | 9.36 | 10.0 |
| `docs` (Viết tài liệu API) | `m01/docs` | `outputs/API_DOCS.md` | 1175 | 1409 | 2584 | 7.12 | 12.34 |
| `api-review` (Review API & rủi ro) | `m01/api-review` | `outputs/API_REVIEW.md` | 1101 | 1381 | 2482 | 8.17 | 17.94 |

## 2. Kết quả gộp branch vào `main` (tích hợp tuần tự)

| Thứ tự | Branch | File trong merge | Xung đột |
|---:|---|---|---|
| 1 | `m01/tests` | `outputs/test_booking_api.py` | Không |
| 2 | `m01/docs` | `outputs/API_DOCS.md` | Không |
| 3 | `m01/api-review` | `outputs/API_REVIEW.md` | Không |

## 3. So sánh với baseline 1 agent chạy tuần tự (chung ngữ cảnh)

| Chỉ số | 3 phiên song song (M01) | Baseline 1 agent tuần tự | Chênh lệch |
|---|---:|---:|---|
| Input tokens | 3535 | 8907 | -5372 |
| Output tokens | 4195 | 4652 | -457 |
| Total tokens | 7730 | 13559 | -5829 (`0.57x`) |
| Tổng thời gian tường (wall) | 20.62s | 18.52s | +2.10s |
| Tổng độ trễ model (cộng dồn) | 24.65s | 18.18s | — |
| Unit test (deterministic) | Đạt (9 test) | Đạt (9 test) | — |
| Tài liệu API (điểm cấu trúc) | 8.0/8 | 8.0/8 | — |
| Review API (lỗi bắt được) | 4/5 | 4/5 | — |

## 4. Chi tiết chấm xác định sau khi gộp (bản M01 song song)

- **Tests (`outputs/test_booking_api.py`):** passed=`True`, ran=`9`, returncode=`0`
- **Docs (`outputs/API_DOCS.md`):** passed=`True`, missing_functions=`[]`, missing_status_codes=`[]`
- **API Review (`outputs/API_REVIEW.md`):** passed=`True`, matched=`{'boundary_overlap': False, 'missing_validation': True, 'cancel_transition': True, 'mutable_reference': True, 'room_validation_inconsistency': True}`

> Ghi chú: Trong môi trường chạy cục bộ này, bộ gọi API có giãn nhịp `GAP_SECONDS=4.5s` để tránh lỗi giới hạn tốc độ (HTTP 429) của gói miễn phí, nên thời gian tường (`wall_s`) của 3 phiên song song bị ảnh hưởng một phần bởi khóa giãn nhịp dùng chung. Khi dùng API có quota song song đầy đủ, độ trễ tường sẽ tiến gần `max(latency)` của từng phiên.
