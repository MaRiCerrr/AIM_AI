# AIM_AI

Bài thực hành của Viet trong chương trình AIM (lộ trình AI Augmented Engineer L2c → L3a). Mỗi phần trong roadmap là một thư mục, đặt tên theo `<mã>-<chủ đề>`.

## Module 1: Prompting
[Đọc tài liệu](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m1)

| Mã | Phần | Thư mục | Trạng thái |
|---|---|---|---|
| P01 | Instruction & context design | [`P01-ac-extraction/`](P01-ac-extraction/) | Đang làm, hạn 01/01/2027 |
| P02 | Few-shot examples | [`P02-few-shot-examples/`](P02-few-shot-examples/) | Chờ mentor duyệt |
| P03 | Prompt robustness | [`P03-prompt-robustness/`](P03-prompt-robustness/) | Chờ mentor duyệt |

**Qua module khi:** ít nhất 90% output đúng schema trên bộ đánh giá (ngưỡng do team đặt) và tốt hơn rõ so với phiên bản prompt trước trên tập holdout.

## Module 2: Skill
[Đọc tài liệu](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2)

| Mã | Phần | Thư mục | Trạng thái |
|---|---|---|---|
| S01 | Agent Skill anatomy | [`S01-agent-skill-anatomy/`](S01-agent-skill-anatomy/) | Chưa bắt đầu |
| S03 | Skill testing & safety | [`S03-skill-testing-safety/`](S03-skill-testing-safety/) | Chưa bắt đầu |
| S04 | Description & trigger engineering | [`S04-description-trigger-engineering/`](S04-description-trigger-engineering/) | Chưa bắt đầu |
| S05 | Skill runtime: tools, scripts & permissions | [`S05-skill-runtime/`](S05-skill-runtime/) | Chưa bắt đầu |
| S06 | Skill instructions: workflows & feedback loops | [`S06-skill-instructions/`](S06-skill-instructions/) | Chưa bắt đầu |
| S07 | Skill distribution & lifecycle | [`S07-skill-distribution-lifecycle/`](S07-skill-distribution-lifecycle/) | Chưa bắt đầu |

**Qua module khi:** trigger precision và recall đạt ngưỡng của team trên ít nhất 20 prompt có nhãn, kết quả hơn baseline, script và quyền đã được đồng đội review.

## Cách làm mỗi phần
1. Mở thư mục của phần đó, đọc đề trong `README.md`.
2. Nếu có `.env.example`, copy thành `.env` rồi điền API key. **Không commit `.env`.**
3. Làm bài, chạy script kiểm tra của đề (nếu có) cho tới khi đạt.
4. Cập nhật ghi chú trong thư mục và cột Trạng thái ở bảng trên.

`outputs/` và `run.log` nằm trong `.gitignore`. Khi cần nộp kết quả chạy, thêm bằng `git add -f`.

## Quy tắc
- Không dán dữ liệu thật của dự án / khách hàng vào model gói miễn phí.
- Không sửa dữ liệu test và script chấm của đề.

Đề bài, dữ liệu test và script chấm trong các phần là của chương trình AIM.
