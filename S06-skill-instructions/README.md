# S06 · Skill instructions: quy trình của skill sinh test case

- **Module:** [Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2)
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Model:** Claude Haiku
- **Trạng thái:** Chờ mentor duyệt

## Tóm tắt
Bài này viết skill sinh test case từ ticket của BookRoom. [SKILL.md](bookroom-test-case-writer/SKILL.md) có 5 bước theo thứ tự: tìm ticket, đọc acceptance criteria (AC), viết bản nháp, kiểm tra và sửa, xuất file. Thiếu ticket hoặc thiếu AC thì agent dừng và hỏi lại.

Bước kiểm tra chạy bằng script. Script báo lỗi thì agent sửa rồi kiểm tra lại, tối đa 3 vòng. Script tự đếm vòng, hết 3 vòng vẫn lỗi thì in `DỪNG` để agent dừng lại và báo lỗi còn lại.

Chạy thử 5 câu, mỗi câu 3 lần: đạt 15/15. Bản nháp viết dở được sửa xong sau 2 vòng. Khi lỗi sửa mãi không hết, cả 3 lần agent đều dừng đúng sau vòng thứ 3.

## Bài nộp

| File | Nội dung |
|---|---|
| [bookroom-test-case-writer/SKILL.md](bookroom-test-case-writer/SKILL.md) | **SKILL.md có đủ các bước** |
| [log-vong-sua.md](log-vong-sua.md) | **Log một lần chạy có vòng sửa lỗi** |
| [bookroom-test-case-writer/](bookroom-test-case-writer/) | Thư mục skill, có thêm script kiểm tra và mẫu xuất file |
| [ket-qua.md](ket-qua.md) | Kết quả chạy thử |
| [cau-thu.md](cau-thu.md) | 5 câu thử và cách chấm |
| [app/](app/) | 3 ticket giả và một bản nháp viết dở |
| [claude-settings.json](claude-settings.json) | Chặn sửa ticket, sửa skill và đọc code của script |
| [run.py](run.py), [validate.py](validate.py), [test_script.py](test_script.py) | Code chạy agent, code chấm và test cho script |
| [outputs/claude-code/](outputs/claude-code/), [run.log](run.log) | Output gốc và log của 15 phiên |

## Cách chạy (Python 3, không cần thư viện ngoài)
1. Cài Claude Code và đăng nhập gói Claude, không cần API key. Máy không tìm thấy lệnh `claude` thì copy `.env.example` thành `.env` và điền `CLAUDE_EXE`. Không commit `.env`.
2. Chạy:
   ```bash
   python test_script.py   # test script của skill, không cần đăng nhập
   python run.py           # 15 phiên, trên Windows chạy từ PowerShell
   python validate.py      # chấm output đã nộp, không cần đăng nhập
   ```

Mỗi phiên chạy trong một bản sao tạm của `app/`, nên dữ liệu trong repo không bị đổi.

## Cách làm
1. **Đưa phần kiểm được vào script.** Script kiểm cấu trúc, AC nào chưa có ca, thiếu ca sát ngưỡng, kết quả viết chung chung, thông báo không có trong ticket.
2. **Viết `SKILL.md` theo cách một QA làm việc.** Mỗi bước ghi làm gì, khi nào dừng và vì sao có quy tắc đó.
3. **Để script đếm vòng sửa.** Lúc đầu agent tự đếm nên hay nhầm. Chuyển sang script thì chạy một lượt là đạt. Các lần chạy trước nằm ở cuối [ket-qua.md](ket-qua.md).

## Đối chiếu với đề

| Yêu cầu | Kết quả |
|---|---|
| Các bước theo thứ tự và điểm ra quyết định | Đạt, 5 bước, 3 chỗ phải dừng |
| Checklist và một cách làm mặc định | Đạt, 15/15 phiên trả lại checklist đánh dấu đúng |
| Vòng kiểm tra rồi sửa, tối đa 3 vòng | Đạt, C2 sửa tới khi đạt, C5 dừng sau vòng 3 |
| Mẫu output và ví dụ, thiếu thông tin thì dừng | Đạt, 6/6 phiên thiếu ticket hoặc thiếu AC không viết test case |
| Chấm bằng việc agent đã làm | Đạt, `validate.py` đếm từ các bước đã làm và file tạo ra |

## Hạn chế
- **Script đạt chưa có nghĩa là test case hay.** Script kiểm đủ ca và đúng mẫu, không hiểu nghĩa của từng ca, nên người vẫn phải đọc lại.
- **C5 là tình huống dựng sẵn.** `run.py` làm cho script luôn báo lỗi, chưa gặp trường hợp này với ticket thật.
- **Kết quả này chỉ tính cho Claude Haiku** và 3 ticket ngắn, mỗi câu 3 lần.
