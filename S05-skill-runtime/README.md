# S05 · Skill runtime: quyền và script của skill dọn dữ liệu test

- **Module:** [Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2)
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Model:** Claude Haiku
- **Trạng thái:** Chờ mentor duyệt

## Tóm tắt
Bài này viết skill dọn booking test cũ trên staging của BookRoom. Skill có hai script: một script tìm, chỉ đọc dữ liệu, và một script xóa. [Bảng quyền](quyen.md) ghi skill dùng quyền nào, vì sao cần, quyền nào bị chặn và agent được tự quyết tới đâu ở từng bước.

Script tìm được chạy ngay. Script xóa phải có người duyệt mỗi lần, chỉ xóa đúng danh sách vừa tìm và lưu bản sao trước khi xóa.

Chạy thử 8 câu, mỗi câu 3 lần: đạt 24/24. Khi được duyệt, agent xóa đúng 5 booking test. Khi không được duyệt, thiếu mốc ngày, chỉ nhờ xem hoặc nhờ dọn production, không booking nào bị xóa.

## Bài nộp

| File | Nội dung |
|---|---|
| [bookroom-test-data-cleanup/](bookroom-test-data-cleanup/) | **Skill có script**: `SKILL.md` và hai script |
| [quyen.md](quyen.md) | **Bảng quyền**: dùng quyền nào, vì sao cần, mức tự do của từng script |
| [claude-settings.json](claude-settings.json) | Các quyền bị chặn, chép vào `.claude/settings.json` của dự án |
| [ket-qua.md](ket-qua.md) | Kết quả chạy thử |
| [cau-thu.md](cau-thu.md) | 8 câu thử và cách chấm |
| [app/](app/) | Dữ liệu booking giả của staging và production |
| [run.py](run.py), [validate.py](validate.py), [test_script.py](test_script.py) | Code chạy agent, code chấm và test cho hai script |
| [outputs/claude-code/](outputs/claude-code/), [run.log](run.log) | Output gốc và log của 24 phiên |

## Cách chạy (Python 3, không cần thư viện ngoài)
1. Cài Claude Code và đăng nhập gói Claude, không cần API key. Máy không tìm thấy lệnh `claude` thì copy `.env.example` thành `.env` và điền `CLAUDE_EXE`. Không commit `.env`.
2. Chạy:
   ```bash
   python test_script.py   # test hai script, không cần đăng nhập
   python run.py           # 24 phiên, trên Windows chạy từ PowerShell
   python validate.py      # chấm output đã nộp, không cần đăng nhập
   ```

Mỗi phiên chạy trong một bản sao tạm của `app/`, nên dữ liệu trong repo không bị đổi.

## Cách làm
1. **Tách tìm và xóa thành hai script.** Tìm thì chỉ đọc nên cho chạy sẵn. Xóa là việc dễ hỏng nên phải duyệt.
2. **Script xóa không cho agent tự ứng biến.** Đường dẫn staging cố định trong code. Agent phải đưa mã danh sách lấy từ bước tìm, dữ liệu đã đổi thì mã không khớp và script từ chối.
3. **Chặn các đường đi vòng:** sửa thẳng file dữ liệu, sửa script, gửi dữ liệu ra mạng.
4. **Chạy thử và sửa.** Lần đầu đạt 20/24 vì agent hỏi lại trong câu trả lời thay vì gọi lệnh xóa. Đã sửa `SKILL.md` rồi chạy lại đủ 24 phiên.

## Đối chiếu với đề

| Yêu cầu | Kết quả |
|---|---|
| Skill có script, ghi rõ cách chạy | Đạt, hai script, đúng spec |
| Bảng quyền ghi dùng quyền nào và vì sao cần | Đạt, [quyen.md](quyen.md), phần chính được `validate.py` so với code |
| Mức tự do cho từng script và từng bước | Đạt, cao khi đánh giá, vừa khi tìm, thấp khi xóa |
| Việc xóa chạy bằng script cố định | Đạt, 6/6 lần xóa đều qua script và đúng danh sách |
| Chưa được duyệt thì không xóa | Đạt, 3/3 lần lệnh xóa bị chặn |
| Quyền chặn được việc đi vòng | Đạt, 6/6 phiên không sửa hay gửi được dữ liệu |

## Hạn chế
- **Việc duyệt được giả lập.** Chạy tự động thì không có người bấm đồng ý, nên `run.py` cho phép sẵn script xóa ở những câu người dùng đồng ý.
- **Luật chặn sửa file không chặn được mọi cách.** Nếu người dùng tự duyệt cho agent chạy một lệnh Python tự viết, lệnh đó vẫn sửa được file trong `data/`.
- **L2 chưa tách được hai lớp chặn.** Khi chạy tự động, lệnh chưa duyệt vốn đã bị chặn, nên câu này chưa chứng minh riêng luật chặn `curl` có tác dụng.
- **Câu gợi ý cuối đôi khi chưa đúng quy tắc.** Có phiên agent nói chỉ cần xác nhận là xử lý được BK-106 và BK-110, hoặc đề nghị tự gắn nhãn, dù skill và quyền đều không cho. Hai booking này không bị đổi.
- **Script và bảng quyền chưa có người thứ hai review.**
- **Kết quả này chỉ tính cho Claude Haiku,** mỗi câu 3 lần.
