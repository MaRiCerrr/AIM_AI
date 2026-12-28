# A01 · Agent loop: agent gỡ lỗi CI

- **Module:** [Agent](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4)
- **Model:** Gemini 3.5 Flash-Lite
- **Trạng thái:** Đã xin mở module Agent trên AIM, đang chờ duyệt nên chưa nộp

## Ghi chú nộp bài
Em làm agent gỡ lỗi CI: agent đọc log, sửa code rồi chạy lại test, test đạt mới tính là xong. Agent có giới hạn số lượt, token và thời gian, và mỗi stop reason đều có cách xử lý riêng.

Em chạy thật bằng Gemini 5 lần: 1 lần sửa đúng cả 2 lỗi, 3 lần dừng đúng giới hạn, 1 lần câu trả lời bị cắt thì agent báo cần người xem. Chỗ còn hạn chế là em mới thử trên một dự án nhỏ, và vài stop reason như `refusal`, `pause_turn` mới thử bằng model giả.

## Đề bài
Vòng lặp quan sát, gọi tool, đánh giá và dừng. Bài mẫu: gỡ lỗi CI. Cần nộp code vòng lặp agent, kèm log một lần dừng đúng giới hạn. Chi tiết ở [DE-BAI.md](DE-BAI.md).

## Bài nộp

| File | Nội dung |
|---|---|
| [agent.py](agent.py) | **Vòng lặp agent**, các giới hạn và cách xử lý từng stop reason |
| [log.md](log.md) | **Log chạy thật:** 1 lần sửa xong lỗi CI, 3 lần dừng đúng giới hạn, 1 lần câu trả lời bị cắt |
| [tools.py](tools.py) | 4 tool: xem danh sách file, đọc file, sửa code, chạy test |
| [gemini.py](gemini.py) | Gọi Gemini, thử lại khi API lỗi tạm thời |
| [test_agent.py](test_agent.py) | 22 test cho từng đường dừng, dùng model giả |
| [chay_thu.py](chay_thu.py) | Chạy thật 5 lần và ghi log, chỉ thay `log.md` khi cả 5 lần đều đúng |
| [du-an/](du-an/) | Dự án BookRoom giả có 2 lỗi, kèm log CI đang đỏ |

## Vòng lặp hoạt động thế nào
1. Còn đủ lượt, token và thời gian thì mới gọi model.
2. Đọc stop reason để quyết định bước tiếp.
3. Model đòi gọi tool thì code kiểm tra lời gọi, chạy, rồi gửi kết quả lại cho model.
4. Model báo xong thì code tự chạy lại test. Đủ số test và đều đạt mới tính là xong, chưa đạt thì gửi lỗi lại để model sửa tiếp.

Dừng ở đâu cũng trả về trạng thái, lý do, file đã sửa và kết quả test lúc đó.

## Kết quả

| Lần chạy | Kết quả | Lý do dừng | Lượt | Token | Giây |
|---|---|---|---|---|---|
| Giới hạn mặc định | `done` | Model báo xong và test đạt | 8 | 12.099 | 10,0 |
| Chỉ cho 3 lượt | `stopped` | **Hết số lượt**, 3/3 | 3 | 2.918 | 2,9 |
| Chỉ cho 3.000 token | `stopped` | **Hết token**, không đủ cho lượt nữa | 3 | 2.918 | 3,0 |
| Chỉ cho 2 giây | `stopped` | **Hết giờ**, ngắt lúc đang chờ API | 3 | 1.760 | 2,4 |
| Mỗi lượt chỉ được viết 8 token | `escalated` | Câu trả lời bị cắt, đã nới gấp đôi một lần vẫn bị | 2 | 1.706 | 69,2 |

Ở lần đầu, agent tìm ra và sửa đúng cả 2 lỗi: đổi giờ sang phút nhân với 100 thay vì 60, và coi hai cuộc họp nối tiếp nhau là trùng giờ.

Lần cuối mất 69,2 giây vì chạm mức 15 lượt gọi mỗi phút của gói Gemini miễn phí. Agent tự chờ rồi gọi lại, log có ghi.

## Giới hạn

| Giới hạn | Mặc định | Khi chạm |
|---|---|---|
| Số lượt gọi model | 25 | Dừng |
| Tổng token | 100.000 | Dừng |
| Tổng thời gian | 15 phút | Dừng, kể cả khi đang chờ API |
| Gọi y hệt khi dự án chưa đổi gì | Lần thứ 3 | Dừng, vì không có tiến triển |
| Tool báo lỗi nhiều lượt liên tiếp | Thử lại 2 lượt | Báo người |
| Báo xong mà test chưa đạt | Sửa tiếp 2 lần | Báo người |
| API lỗi tạm thời, hoặc im lặng quá 2 phút | Gọi lại 3 lần, chờ lâu dần | Báo người |
| API bắt chờ hơn 2 phút, như khi hết quota | Không gọi lại | Báo người |

Chạy lại test sau khi sửa code không bị tính là lặp, vì dự án đã đổi.

## Xử lý từng stop reason
Tên gọi theo Claude. `gemini.py` đổi trạng thái của Gemini sang các tên này.

| Stop reason | Gemini | Xử lý | Đã kiểm bằng |
|---|---|---|---|
| `tool_use` | `requires_action` | Kiểm tra, chạy tool, gửi kết quả lại | Chạy thật |
| `end_turn` | `completed` | Chạy lại test rồi mới kết luận | Chạy thật |
| `max_tokens` | `incomplete` | Bỏ câu bị cắt, không chạy tool trong đó. Nới gấp đôi một lần, vẫn bị cắt thì báo người | Chạy thật |
| `model_context_window_exceeded` | | Báo người | Model giả |
| `pause_turn` | | Gửi lại nguyên văn để model làm tiếp | Model giả |
| `refusal` | | Báo người, không tự thử lại | Model giả |
| `stop_sequence` và mọi giá trị lạ | `failed`, `cancelled`... | Báo người kèm tên trạng thái, không bỏ qua | Model giả |

"Báo người" là agent dừng với trạng thái `escalated` kèm lý do.

## Đối chiếu yêu cầu

| Nguồn | Yêu cầu | Trong bài |
|---|---|---|
| Lộ trình | Code vòng lặp, kèm log một lần dừng đúng giới hạn | `agent.py`, `log.md` lần 2 đến 4 |
| Lộ trình | Giới hạn số lượt, token và thời gian | `Limits` trong `agent.py`, mỗi loại có một lần chạy thật |
| Lộ trình, DoD mục 1 | Xử lý rõ từng stop reason, không lỗi âm thầm | Bảng ở trên |
| DoD mục 9 | Nhiều đường dừng: tự xong, hết lượt, hết token, hết giờ, không tiến triển, báo người | Mục Giới hạn |
| Evaluation gateway | Chặn lặp vô hạn, kể cả gọi qua gọi lại hai tool | `no_progress`, có 2 test |
| Evaluation gateway | Kiểm tra bằng test, không tin lời model | Bước 4 của vòng lặp |

## Cách chạy
Cần Python 3.11 trở lên, không cần thư viện ngoài. Đặt `GEMINI_API_KEY` trong biến môi trường hoặc trong `../P01-ac-extraction/.env`, rồi chạy:

```bash
python test_agent.py   # test các đường dừng, không gọi API
python chay_thu.py     # chạy thật 5 lần, ghi log.md
```

Trong lúc chạy, log được ghi dần vào `log-dang-chay.md`. Bị ngắt hoặc có lần chạy sai thì `log.md` cũ vẫn giữ nguyên.

Agent sửa trên bản sao tạm, `du-an/` luôn giữ nguyên lỗi để chạy lại được.

## Hạn chế
- Mới chạy thật một lần cho mỗi giới hạn, trên một dự án nhỏ. Đo độ ổn định qua nhiều lần chạy là phần của A03.
- Giới hạn token vẫn có thể vượt một ít. Code ước lượng lượt sau tốn ít nhất bằng lượt trước, nhưng thực tế thường tốn hơn.
- Thời gian cũng có thể vượt giới hạn. Lúc dừng, agent còn chạy lại test, thêm tối đa khoảng 30 giây. API trả dữ liệu nhỏ giọt, hoặc code được sửa mở thêm tiến trình con, có thể kéo dài hơn nữa.
- Code do model sửa được chạy thẳng trên máy, chỉ có giới hạn thời gian và không nhận được API key. Dự án thật nên chạy trong container.
