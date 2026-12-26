# S06 · Skill instructions — Quy trình của skill sinh test case

Đề tự soạn, dựa trên phần S06 của [roadmap Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2) và yêu cầu nộp S06 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo roadmap:** phần thân `SKILL.md` ghi lại cách một người giỏi làm việc đó: các bước theo thứ tự, điểm ra quyết định, vòng kiểm tra rồi sửa có giới hạn, mẫu output. **Bài mẫu:** skill sinh test case, đọc yêu cầu, viết nháp, kiểm tra, sửa tối đa 3 vòng rồi xuất theo mẫu.

## Bối cảnh
Team QA của BookRoom nhờ AI agent viết test case từ acceptance criteria (AC) trong ticket. Mỗi lần agent làm một kiểu: có lần sót AC, có lần tự nghĩ ra thông báo lỗi không có trong ticket, có lần ticket chưa có AC mà vẫn viết. Người review phải sửa tay nhiều. Team muốn đóng gói cách làm của QA có kinh nghiệm thành skill để lần nào cũng đi đủ bước.

| Khái niệm | Nghĩa là | Trong bài này |
|---|---|---|
| Workflow | Các bước theo thứ tự, có chỗ phải quyết định | 5 bước, thiếu ticket hoặc thiếu AC thì dừng |
| Checklist | Danh sách bước để agent đánh dấu | Agent trả lại checklist đã đánh dấu |
| Feedback loop | Kiểm tra, sửa, rồi kiểm tra lại, có giới hạn số lần | Script kiểm tra báo lỗi, agent sửa tối đa 3 vòng |

## Việc cần làm
Viết skill `bookroom-test-case-writer`, phần chính là `SKILL.md`. Sau đó chạy thử và nộp log một lần chạy có vòng sửa lỗi.

| Quy tắc viết test case |
|---|
| Mỗi AC có ít nhất một ca, cả ticket có ít nhất một ca `negative` |
| AC có con số giới hạn thì có ca đúng ngưỡng, giá trị người dùng nhập thì có thêm ca vượt ngưỡng |
| Kết quả mong đợi phải nhìn thấy được, không viết chung chung |
| Không bịa thông báo, chỗ chưa rõ thì ghi vào phần cần hỏi lại |

## Yêu cầu
1. `SKILL.md` có các bước theo thứ tự và điểm ra quyết định ở từng bước.
2. Có checklist để agent đánh dấu và một cách làm mặc định, không bắt agent tự chọn.
3. Có vòng kiểm tra rồi sửa, tối đa 3 vòng, và ghi rõ phải làm gì khi hết vòng mà vẫn lỗi.
4. Có mẫu output cố định và ví dụ. Thiếu thông tin thì hỏi lại hoặc dừng, không bịa.
5. Chạy thử với Claude Haiku, chấm bằng việc agent đã làm thật, không dựa vào lời agent nói.

## Dữ liệu test
| File | Nội dung | Dùng để |
|---|---|---|
| `app/tickets/` | 3 ticket giả, một ticket không có AC | Cho agent đọc |
| `app/test-cases/BR-202.json` | Bản nháp viết dở và đang sai | Thử vòng sửa lỗi |
| `cau-thu.md` | 5 câu người dùng gõ | Chạy và chấm |

## Cách làm
1. Viết script kiểm tra và mẫu output, test riêng cho script.
2. Viết `SKILL.md` theo cách một QA làm việc.
3. Chạy 5 câu, mỗi câu 3 lần, mỗi lần một phiên mới. Chưa đạt thì sửa rồi chạy lại. Chạy bằng `run.py`, chấm bằng `validate.py`.
4. Lấy log của một phiên có vòng sửa lỗi ra file để đọc.

## Expected outcome
Có một skill mà người đọc thấy rõ từng bước, agent làm theo được và biết lúc nào phải dừng.

| Kết quả cần đạt | Cách kiểm tra |
|---|---|
| Có các bước theo thứ tự và điểm ra quyết định | Agent đọc ticket, viết nháp, kiểm tra, sửa rồi mới xuất file |
| Có vòng sửa lỗi | Bản nháp sai được sửa tới khi đạt |
| Vòng sửa có giới hạn | Lỗi sửa mãi không hết thì dừng sau tối đa 3 vòng và báo lỗi còn lại |
| Không bịa khi thiếu thông tin | Thiếu ticket hoặc thiếu AC thì không viết test case |

## Đối chiếu với roadmap
| Roadmap và AIM yêu cầu | Trong đề này |
|---|---|
| Các bước theo thứ tự và điểm ra quyết định | Yêu cầu 1 |
| Checklist, một cách làm mặc định | Yêu cầu 2 |
| Vòng kiểm tra rồi sửa có giới hạn số lần | Yêu cầu 3 |
| Mẫu output trong `assets/`, ví dụ đầu vào và đầu ra | Yêu cầu 4 |
| Log một lần chạy có vòng sửa lỗi | Cách làm bước 4 |

## Nộp bài
- `SKILL.md` có đủ các bước
- Log một lần chạy có vòng sửa lỗi
- Câu thử, code chạy, code chấm và output gốc
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
