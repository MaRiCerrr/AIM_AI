# A02 · Planning & state: refactor nhiều file

- **Module:** [Agent](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4)
- **Model:** Gemini 3.5 Flash-Lite
- **Trạng thái:** Chờ mentor duyệt

## Ghi chú nộp bài
Agent tự lập kế hoạch, làm từng bước và lưu tiến độ ra file. Khi chạy thật, agent bị tắt ngang ở 4 thời điểm khác nhau và có một bước bị cố ý làm hỏng. Agent vẫn làm tiếp từ điểm lưu, lập lại kế hoạch cho bước hỏng và hoàn thành việc refactor. Code mới đạt toàn bộ test và cho kết quả giống hệt code gốc trên 500 bộ lịch ngẫu nhiên.

## Đề bài
Giữ mục tiêu và trạng thái qua nhiều bước. Bài mẫu: refactor nhiều file. Cần nộp link file kế hoạch và trạng thái, kèm log chạy tiếp sau khi dừng giữa chừng. Chi tiết ở [DE-BAI.md](DE-BAI.md).

## Bài nộp

| File | Nội dung |
|---|---|
| [trang-thai/luc-bi-ngat.json](trang-thai/luc-bi-ngat.json) | **Kế hoạch và trạng thái lúc bị tắt ngang** khi đang sửa file ở bước 2 |
| [trang-thai/sau-khi-xong.json](trang-thai/sau-khi-xong.json) | **Kế hoạch và trạng thái khi xong việc** |
| [log.md](log.md) | **Log chạy tiếp**, kèm kết quả kiểm tra và code đã đổi |
| [agent.py](agent.py) | Lập kế hoạch, làm từng bước, lập lại kế hoạch khi hỏng |
| [state.py](state.py) | Lưu trạng thái và điểm lưu, khoá chống hai agent chạy cùng lúc |
| [project.py](project.py) | Các tool đọc, sửa file và cách kiểm tra một bước đã xong |
| [team.py](team.py) | Kênh thông báo giả của team, tự bỏ tin trùng |
| [gemini.py](gemini.py) | Gọi Gemini, thử lại khi API lỗi tạm thời |
| [test_agent.py](test_agent.py) | 21 test, dùng model giả |
| [chay_thu.py](chay_thu.py) | Chạy thật với các tình huống tắt ngang và hỏng bước |
| [du-an/](du-an/) | Dự án BookRoom giả, 4 file cùng viết lại một đoạn đổi giờ |

## Agent hoạt động thế nào
1. **Lập kế hoạch.** Model đọc code rồi chia việc thành các bước, mỗi bước sửa một file và có `done_when` là điều kiện để code tự kiểm. Kế hoạch bỏ sót phần nào của mục tiêu thì bị trả lại.
2. **Làm từng bước.** Mỗi bước là một cuộc trò chuyện mới, chỉ gồm mục tiêu, kế hoạch và việc của bước đó. Model chỉ ghi được vào file của bước đang làm.
3. **Kiểm tra.** Model báo xong thì code tự kiểm lại, chưa đạt thì trả về cho model sửa tiếp.
4. **Lưu.** Đạt hết mới chép dự án thành điểm lưu, đánh dấu xong rồi báo team.
5. **Lập lại kế hoạch.** Bước không làm được thì quay về điểm lưu và lập lại phần còn lại, tối đa 2 lần. Vẫn hỏng thì dừng ở trạng thái `escalated` để người xem.

Một bước chỉ được tính là xong khi đạt cả 4 điều kiện:

| Kiểm tra | Bắt được gì |
|---|---|
| `done_when`: hàm phải có, hàm phải được dùng, đoạn code phải bỏ | Chỉ import hoặc nhắc tên hàm trong chú thích mà không dùng |
| So phần mô tả, vị trí import và dòng trống | Mất phần mô tả có sẵn, import đặt sai chỗ |
| Toàn bộ test của dự án | Lỗi mà test đã có |
| So với code gốc trên 500 bộ lịch ngẫu nhiên | Hành vi bị đổi mà test không thấy |

## Khi bị tắt ngang

| Bị tắt lúc | Khi chạy lại |
|---|---|
| Đang sửa file | Bỏ phần sửa dở, làm lại bước đó từ điểm lưu gần nhất |
| Đang ghi `state.json` | File cũ còn nguyên, làm lại bước đó từ điểm lưu gần nhất |
| Đã lưu bước, chưa báo team | Báo team rồi làm bước tiếp theo |
| Đã báo team, chưa kịp ghi lại | Gửi lại cùng mã, team thấy trùng nên bỏ qua |
| Đang lập lại kế hoạch | Lập tiếp với lý do cũ, không tính thêm lần nào |

Bốn dòng đầu có trong lần chạy thật, dòng cuối kiểm bằng model giả. Số lần gọi model và token được cộng dồn khi chạy lại, tối đa 80 lần và 300.000 token. Trước mỗi lần gọi, code giữ chỗ token cho cả câu hỏi và câu trả lời dài nhất, không đủ thì dừng.

## Kết quả

| Kiểm tra | Kết quả |
|---|---|
| Bị tắt ngang 4 lần vẫn làm xong việc | Đạt |
| Bước đã lưu xong không bị làm lại | Đạt |
| Mỗi bước xong báo team đúng một lần | Đạt |
| Bước hỏng thì lập lại kế hoạch và làm được | Đạt |
| Đạt mục tiêu và toàn bộ test | Đạt |
| Kết quả giống hệt code gốc trên 500 bộ lịch ngẫu nhiên | Đạt |
| Phần mô tả còn nguyên, import và dòng trống đúng chỗ | Đạt |
| Chạy lại khi đã xong thì không gọi model | Đạt |

Tổng cộng 42 lần gọi model, 45.385 token, khoảng 5 phút rưỡi. Bước 5 hỏng là do script cố ý chỉ cho một lượt, agent lập lại kế hoạch và làm xong việc đó ở bước 6.

Ở bước 2 và bước 6, model báo xong khi import còn đặt lệch dòng. Code trả lại và model tự sửa, dù test của dự án lúc đó không thấy vấn đề gì.

## Đối chiếu yêu cầu

| Nguồn | Yêu cầu | Trong bài |
|---|---|---|
| Lộ trình | Kế hoạch và tiến độ được lưu ra file | `trang-thai/` |
| Lộ trình | Dừng giữa chừng vẫn tiếp tục được từ checkpoint | `log.md`, các dòng "BỊ TẮT NGANG" và "Chạy lại" |
| DoD mục 2 | Ngữ cảnh mới đọc kế hoạch và tiến độ đã lưu để làm tiếp | Mỗi bước là một cuộc trò chuyện mới, mỗi lần chạy lại là một tiến trình mới |
| DoD mục 11 | Kế hoạch có cấu trúc, có `done_when`, lập lại khi bước hỏng | `plan_problem` trong `project.py`, `replan` trong `agent.py` |
| DoD mục 14 | Điểm lưu sau mỗi bước, hành động không bị lặp khi chạy tiếp | `checkpoint` và `notify` trong `state.py`, `team.py` |

## Cách chạy
Cần Python 3.11 trở lên, không cần thư viện ngoài. Đặt `GEMINI_API_KEY` trong biến môi trường hoặc trong `../P01-ac-extraction/.env`, rồi chạy:

```bash
python test_agent.py   # chạy test, không gọi API
python chay_thu.py     # chạy thật với các tình huống tắt ngang, ghi log.md và trang-thai/
python agent.py        # chạy agent bình thường, bị ngắt thì chạy lại đúng lệnh này
```

Agent làm trên bản sao trong `chay/`, `du-an/` luôn giữ nguyên. Việc đã xong thì agent không làm lại, muốn chạy từ đầu thì xoá `chay/`.

## Phạm vi
- Dự án mẫu nhỏ, chỉ 4 file cần sửa.
- Kênh thông báo của team là bản giả. Khi dùng dịch vụ thật, dịch vụ đó cũng phải nhận mã chống trùng.
- Phần so với code gốc chỉ dùng giờ đúng định dạng "HH:MM".
