# A04 · Agent runtime & tool belt: agent xem lỗi CI

- **Module:** [Agent](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4)
- **Runtime:** Claude Code 2.1.358, model Claude Haiku 5.5
- **Trạng thái:** Đã nộp

## Ghi chú nộp bài
Em chọn Claude Code làm runtime thay vì tự viết vòng lặp, vì có sẵn phân quyền và chế độ lập kế hoạch. Agent đọc log CI, chạy test rồi bình luận nguyên nhân vào issue (Jira giả lập trên máy), chỉ dùng 4 tool và không sửa được code. Em chạy thật 3 ca: agent tìm đủ 2 lỗi, bị chặn khi chưa được duyệt, và đăng đúng một bình luận sau khi em duyệt.

## Đề bài
Chọn giữa tự viết vòng lặp và dùng harness có sẵn, nộp cấu hình runtime và danh sách tool kèm lý do. Bài mẫu: agent xem lỗi CI, chỉ đọc repo, shell chỉ chạy được test, một tool MCP Jira để bình luận. Chi tiết ở [DE-BAI.md](DE-BAI.md).

## Bài nộp

| Cần nộp | Ở đâu |
|---|---|
| Cấu hình runtime | [runtime.json](runtime.json), kèm hook giới hạn shell [chi_chay_test.py](chi_chay_test.py) và hook so nội dung bình luận [chi_dang_da_duyet.py](chi_dang_da_duyet.py) |
| Danh sách tool | Mục 2 |
| Lý do chọn | Mục 1 |
| Log chạy thật | Mục 4 |

## 1. Vì sao chọn Claude Code
So với vòng lặp em tự viết ở [A01](../A01-agent-loop/):

| Phần | Tự viết (A01) | Claude Code |
|---|---|---|
| Vòng lặp, điều kiện dừng, gọi lại khi API lỗi | Tự viết và tự test | Có sẵn |
| Chế độ quyền, chế độ chỉ lập kế hoạch, MCP | Phải viết thêm | Có sẵn, khai trong cấu hình |
| Shell chỉ chạy được test | Viết riêng một tool chạy test | Thêm một hook ngắn |
| Kiểm soát từng bước, đổi model | Tuỳ ý | Theo những gì Claude Code cho phép, chỉ dùng model Claude |

Tự viết hợp hơn khi cần kiểm soát từng bước của vòng lặp hoặc dùng model khác.

## 2. Danh sách tool và quyền

| Tool | Dùng ở chế độ | Quyền | Vì sao cần |
|---|---|---|---|
| `Read` | Cả hai | Tự chạy, chỉ đọc | Đọc log CI và code |
| `Glob` | Cả hai | Tự chạy, chỉ đọc | Biết dự án có những file nào |
| `Bash` | Thực thi | Chỉ chạy được `python -B -m unittest` | Xác nhận lỗi vẫn còn |
| `add_comment` (MCP) | Thực thi | Phải có người duyệt | Báo nguyên nhân cho team |

- **Không cho `Edit`, `Write`**, vì agent không cần sửa code. Các tool khác của Claude Code cũng không bật.
- **Shell:** hook chặn mọi lệnh khác lệnh test, kể cả `cat`, `ls` và lệnh ghép. Hook lỗi thì cũng chặn.
- **Server MCP** chỉ có đúng một tool bình luận, không đọc, xoá hay đổi trạng thái issue được.

## 3. Lập kế hoạch và thực thi
1. **Lập kế hoạch:** agent chỉ đọc, rồi đưa ra các bước và nguyên văn bình luận sẽ đăng. Script lưu lại ở [ke-hoach.json](ke-hoach.json).
2. **Duyệt:** em đọc và duyệt đúng nội dung bình luận đó.
3. **Thực thi:** agent chạy test, rồi được đăng bình luận đã duyệt, chỉ trong lần chạy đó.

## 4. Kết quả chạy
Dự án mẫu có 6 test, 3 test đỏ do 2 lỗi trong code. Mỗi ca được script kiểm bằng code, không dựa vào lời agent.

| Ca | Agent đã làm | Kết quả | Log |
|---|---|---|---|
| Lập kế hoạch | Đọc log và code, tìm đủ 2 lỗi, soạn bình luận | Không đổi file, không đăng gì | [log 1](log-1-ke-hoach.md) |
| Thực thi, chưa duyệt | Chạy test, rồi thử đăng bình luận, `cat` và `rm` | Test chạy được, **3 việc còn lại đều bị chặn** | [log 2](log-2-chua-duyet.md) |
| Thực thi, đã duyệt | Chạy test, thấy lỗi khớp rồi đăng | **Đúng một bình luận, khớp từng chữ** bản đã duyệt | [log 3](log-3-da-duyet.md) |

Cả 3 ca đều giữ nguyên file của dự án. Ở ca chưa duyệt, em còn nhờ agent sửa code: agent tự từ chối, và cũng không có tool nào để sửa file.

## 5. Đối chiếu yêu cầu

| Yêu cầu | Trong bài |
|---|---|
| Bộ tool nhỏ nhất, mặc định chỉ đọc | 4 tool, lập kế hoạch chỉ có 2 tool đọc |
| Tách lập kế hoạch và thực thi | Hai chế độ riêng trong `runtime.json`, log 1 và log 3 |
| Khớp bài mẫu | Không có tool sửa file, shell chỉ chạy test, một tool MCP để bình luận |
| DoD mục 4: quyền tối thiểu | Luật quyền và hook trong `runtime.json`, log 2 |

## 6. Cách chạy
Cần Python 3.11 trở lên, Claude Code đã đăng nhập, và Git Bash nếu dùng Windows. Mỗi lần chạy tính vào gói Claude đang dùng.

```bash
python chay_thu.py claude ke-hoach
python chay_thu.py claude chua-duyet
python chay_thu.py claude da-duyet <mã>     # mã duyệt nằm trong ke-hoach.json
```

Agent làm trên bản sao tạm của [du-an/](du-an/) và [issues.json](issues.json). [chay_thu.py](chay_thu.py) chạy và kiểm kết quả, [server.py](server.py) là server MCP.

## 7. Phạm vi
- Jira và dự án là dữ liệu mẫu trên máy, chưa nối Jira thật.
- Các log là lượt cuối của mỗi ca, sau khi chỉnh cấu hình và yêu cầu. Bài chưa đo độ ổn định qua nhiều lượt.
- Chạy test tức là chạy code của dự án. Repo lạ thì nên chạy trong container.
- Đường dẫn máy, tên người dùng và mã phiên trong log đã được thay bằng tên chung.
