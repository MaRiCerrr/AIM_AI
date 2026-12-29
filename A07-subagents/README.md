# A07 · Subagents

- **Module:** [Agent](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4)
- **Model:** Gemini 3.5 Flash-Lite
- **Trạng thái:** Chưa nộp

## Ghi chú nộp bài
Em thiết kế 2 subagent chuyên biệt có ngữ cảnh cô lập (`log-investigator` và `config-auditor`), cấu hình nạp trực tiếp từ frontmatter Markdown trong `subagents/` theo chuẩn Claude Code (`name`, `description`, `tools`, `model`). Mỗi subagent có mô tả hẹp, tool read-only tối thiểu tách theo thư mục (`logs/` hoặc `repo/`), không có tool giao việc tiếp (`max_depth = 1`) và bắt buộc trả JSON đúng schema. Agent chính chỉ chạy song song các việc độc lập (`delegate_parallel` cho 2 file log), sau đó chạy tuần tự bước phụ thuộc (`delegate_single` cho `config-auditor`). Kết quả được xác minh hai lớp: code kiểm schema và đối chiếu từng trích dẫn `{file, line, excerpt}` với file nguồn thật, rồi agent chính gọi `verify_line` trước khi kết luận. Kiểm thử offline đạt 7/7; chạy thật với Gemini hoàn tất trong 4 lượt, giảm 68,8% dữ liệu tool đưa vào ngữ cảnh agent chính (8.175 → 2.554 ký tự), 7/7 trích dẫn khớp nguyên văn.

## Đề bài
Giao việc phụ cho agent con có ngữ cảnh riêng; nộp link mô tả các subagent kèm log một lần giao việc và kết quả trả về. Chi tiết ở [DE-BAI.md](DE-BAI.md).

## Bài nộp

| Cần nộp | Ở đâu |
|---|---|
| **Mô tả các subagent (kiến trúc, quyền, schema, xác minh)** | [SUBAGENTS.md](SUBAGENTS.md) |
| **Định nghĩa `log-investigator` (frontmatter + prompt)** | [subagents/log-investigator.md](subagents/log-investigator.md) |
| **Định nghĩa `config-auditor` (frontmatter + prompt)** | [subagents/config-auditor.md](subagents/config-auditor.md) |
| **Log một lần giao việc thật và kết quả trả về** | [log-giao-viec.md](log-giao-viec.md) ([run-result.json](run-result.json)) |
| **Bộ kiểm thử offline** | [test_subagents.py](test_subagents.py) |

## Danh sách Subagents

| Subagent | Nhiệm vụ hẹp | Tool được phép | Sandbox | Output |
|---|---|---|---|---|
| `log-investigator` | Đọc **1** file log lớn để tìm nguyên nhân gốc | `search_log`, `read_log_range` | Chỉ `du-lieu/logs/` | JSON có `severity`, `error_signature`, `root_cause`, `evidence[]`, `confidence`, `recommended_check` |
| `config-auditor` | Đối chiếu cấu hình & changelog với dấu hiệu từ log | `read_doc` | Chỉ `du-lieu/repo/` | JSON có `version`, `matches_log_symptom`, `relevant_findings[]`, `conclusion` |

## Kết quả chạy

- **Kiểm thử offline** (`python -B -m unittest -v test_subagents.py`): **7/7 đạt** (0,064 giây).
  - Kiểm nạp frontmatter, tool tối thiểu, cấm tool giao việc đệ quy (`max_depth = 1`).
  - Kiểm sandbox chặn path traversal (`../logs/...`) và đọc chéo scope.
  - Kiểm cô lập ngữ cảnh (`steps` của subagent chỉ bắt đầu bằng đúng 1 brief).
  - Kiểm `verify_schema` bắt thiếu trường và `verify_evidence` bắt trích dẫn bịa.
  - Kiểm chạy song song thật bằng `threading.Barrier(2)` cho việc độc lập và chạy tuần tự khi có `depends_on`.
- **Chạy thật với Gemini** (`python -B chay_thu.py`, log đầy đủ ở [log-giao-viec.md](log-giao-viec.md)):
  - **Đợt 1 (`parallel`, 11.921 ms):** 2 subagent `log-investigator` đọc song song `api-gateway.log` (1.200 dòng) và `booking-worker.log` (1.200 dòng) trên 2 ngữ cảnh riêng. Schema: **ĐẠT**; trích dẫn: **5/5 khớp nguyên văn**.
  - **Đợt 2 (`sequential`, 42.063 ms):** subagent `config-auditor` đối chiếu `config.yaml` và `CHANGELOG.md` sau khi đã có kết quả Đợt 1. Ở lượt 1 thử `repo/config.yaml` nên bị sandbox chặn, tự sửa thành `config.yaml` ở lượt 2. Schema: **ĐẠT**; trích dẫn: **2/2 khớp nguyên văn**.
  - **Agent chính xác minh (`verify_line`):** tự kiểm chứng **3/3** dòng mấu chốt (`api-gateway.log:628`, `booking-worker.log:748`, `config.yaml:4`) trước khi xuất báo cáo cuối.
  - **Cô lập ngữ cảnh:** tool thô bên trong subagent `8.175` ký tự → tóm tắt đưa về agent chính `2.554` ký tự (**giảm 68,8%**).

## Đối chiếu yêu cầu

| Yêu cầu | Trong bài |
|---|---|
| Mỗi subagent có mô tả hẹp, ít tool và định dạng output rõ | Nạp từ frontmatter [subagents/log-investigator.md](subagents/log-investigator.md) và [subagents/config-auditor.md](subagents/config-auditor.md); validate bằng `verify_schema()` trong [subagents.py](subagents.py) |
| Chỉ chạy song song các việc độc lập | Đợt 1 chạy `parallel` cho 2 file log độc lập; Đợt 2 chạy `sequential` cho bước đối chiếu phụ thuộc |
| DoD M4 mục 6: cô lập tác vụ nặng ngữ cảnh & xác minh output | Cô lập `steps = [brief]` riêng cho từng subagent; xác minh 2 lớp (`verify_evidence()` bằng code + `verify_line` của agent chính) |

## Cách chạy
Cần Python 3.11 trở lên và `GEMINI_API_KEY` (biến môi trường, hoặc `../P01-ac-extraction/.env`) cho phần chạy thật.

```bash
python -B tao_du_lieu.py                      # sinh lại dữ liệu log & cấu hình
python -B -m unittest -v test_subagents.py    # kiểm thử offline, không gọi API
python -B chay_thu.py                         # chạy thật với Gemini và xuất log-giao-viec.md
```

## Phạm vi và hạn chế
- Mỗi subagent mới có 1 lần chạy thật với Gemini, chưa đo độ ổn định qua nhiều lượt.
- Trong log thật, `config-auditor` đã nêu đúng `db_pool_max: 20` và dòng `expiry-sweeper` trong `CHANGELOG.md`, nhưng câu `conclusion` nhắc tới idempotency mà chưa trích trực tiếp dòng `confirm_booking_require_idempotency_key: false` (`config.yaml:11` / `CHANGELOG.md:5`).
- Dữ liệu log được sinh tổng hợp (1.200 dòng/file) để dễ tái lập và kiểm chứng.
