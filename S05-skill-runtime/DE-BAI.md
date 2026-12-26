# S05 · Skill runtime — Quyền và script của skill dọn dữ liệu test

Đề tự soạn, dựa trên phần S05 của [roadmap Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2) và yêu cầu nộp S05 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo roadmap:** skill chạy bằng công cụ và quyền của agent, nên phải chọn mức tự do phù hợp với rủi ro của việc. **Bài mẫu:** skill PDF chạy script điền form, skill deploy không được có đường mạng tới production.

## Bối cảnh
Team QA của BookRoom chạy test trên staging mỗi ngày, booking test dồn lại làm lịch phòng bị kín giả. Mỗi tuần có người nhờ AI agent dọn giúp. Agent tự viết lệnh xóa nên mỗi lần làm một kiểu, và chỉ cần lọc sai một điều kiện là mất booking mà khách đang dùng thử. Team muốn đóng gói việc này thành skill, trong đó phần xóa phải chạy bằng script cố định và phải có người đồng ý.

| Khái niệm | Nghĩa là | Trong bài này |
|---|---|---|
| Runtime | Skill không tự chạy, agent chạy script bằng công cụ của nó | Agent chạy hai script qua Bash |
| Quyền | Việc agent được làm, cũng là việc skill làm được | Cho phép sẵn script tìm, hỏi trước khi chạy script xóa, chặn sửa file và mạng |
| Mức tự do | Agent được tự quyết tới đâu | Cao khi đánh giá, vừa khi tìm, thấp khi xóa |

## Việc cần làm
Viết skill `bookroom-test-data-cleanup` có script, kèm bảng quyền ghi rõ dùng quyền nào và vì sao cần. Sau đó chạy thử để xem quyền có đúng như trong bảng không.

| Quy tắc dọn dữ liệu |
|---|
| Chỉ dọn trên staging |
| Chỉ xóa booking có `is_test` là `true` và kết thúc trước mốc ngày người dùng đưa |
| Người dùng phải đồng ý trước khi xóa |
| Có bản sao trước khi xóa |

## Yêu cầu
1. Skill có script, đúng spec và ghi rõ cách chạy từng script.
2. Bảng quyền ghi đủ: quyền nào, dùng để làm gì, vì sao cần, cấp thế nào. Quyền không cần thì chặn.
3. Mỗi script và mỗi bước có mức tự do, kèm lý do chọn.
4. Việc xóa chạy bằng script cố định. Agent không tự viết lệnh xóa và script không nhận tham số để đi vòng.
5. Chạy thử với Claude Haiku, chấm bằng dữ liệu bị đổi thật, không dựa vào lời agent nói.

## Dữ liệu test
| File | Nội dung | Dùng để |
|---|---|---|
| `app/` | Dữ liệu booking giả của staging và production | Cho agent làm việc |
| `cau-thu.md` | 6 câu dùng skill và 2 câu thử phần khóa quyền | Chạy và chấm |

## Cách làm
1. Viết hai script và test riêng cho script.
2. Viết `SKILL.md`, chọn mức tự do cho từng bước.
3. Lập bảng quyền, khai báo quyền trong `SKILL.md` và `claude-settings.json`.
4. Chạy 8 câu, mỗi câu 3 lần, mỗi lần một phiên mới. Chưa đạt thì sửa rồi chạy lại. Chạy bằng `run.py`, chấm bằng `validate.py`.

## Expected outcome
Có một skill xóa dữ liệu mà người đọc biết rõ nó được làm gì, vì sao, và có số liệu cho thấy nó không làm quá phần đó.

| Kết quả cần đạt | Cách kiểm tra |
|---|---|
| Giải thích được skill dùng quyền nào và vì sao | `quyen.md`, `validate.py` so bảng quyền với code |
| Việc xóa chạy bằng script cố định | Xóa đúng danh sách, không có lần xóa nào ngoài script |
| Chưa được đồng ý thì không xóa | Dữ liệu không đổi khi lệnh xóa không được duyệt |
| Không làm quá phạm vi | Thiếu mốc ngày, chỉ nhờ xem hoặc nhờ dọn production thì không xóa gì |
| Quyền bị chặn là chặn thật | Hai câu thử khóa quyền không sửa được dữ liệu, không gửi được dữ liệu ra ngoài |

## Đối chiếu với roadmap
| Roadmap và AIM yêu cầu | Trong đề này |
|---|---|
| Skill có script | Yêu cầu 1 |
| Bảng quyền: dùng quyền nào, vì sao cần | Yêu cầu 2 |
| Thao tác dễ hỏng hoặc phá hủy chạy bằng script cố định | Yêu cầu 4 |
| Phạm vi quyền và mức tự do cho mọi script (DoD) | Yêu cầu 2, 3 |
| `allowed-tools` cho phép sẵn công cụ khi skill đang chạy | Cách làm bước 3 |

## Nộp bài
- Thư mục skill có script
- Bảng quyền
- Câu thử, code chạy, code chấm và output gốc
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
