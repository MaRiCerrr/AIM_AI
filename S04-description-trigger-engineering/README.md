# S04 · Description & trigger engineering: mô tả skill review kịch bản JMeter

- **Module:** [Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2)
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Model:** Claude Haiku
- **Trạng thái:** Chờ mentor duyệt

## Tóm tắt
Bài này viết mô tả cho skill review file `.jmx`, để agent gọi skill khi cần review kịch bản và im lặng khi được hỏi lý thuyết load testing. Dự án có thêm hai skill gần giống để xem agent có gọi nhầm không.

Bản cuối là [v3](mo-ta.md). Trên 20 câu holdout mới, v3 chọn đúng skill cả 20 câu: gọi đủ 10 câu cần gọi và không bị gọi ở 10 câu còn lại. Đây là lần chấm thứ tư. Ba lần trước v3 đều đúng 9/10 nhưng chưa đủ 90% precision và recall, nên được sửa tiếp và chấm lại bằng câu mới.

Lỗi hay gặp nhất là không gọi skill: agent tự đọc file `.jmx` rồi trả lời luôn. Mô tả vì vậy ghi rõ gọi skill trước rồi mới đọc file.

## Bài nộp

| File | Nội dung |
|---|---|
| [mo-ta.md](mo-ta.md) | **Mô tả của skill**, bản v3 và hai bản trước |
| [ket-qua.md](ket-qua.md) | **Danh sách câu hỏi đã thử** và skill có được gọi hay không |
| [jmeter-plan-review/](jmeter-plan-review/) | Thư mục skill, dùng mô tả v3 |
| [dev.md](dev.md) | 54 câu để xem lỗi và sửa mô tả, gồm ba bộ holdout đã chấm |
| [holdout.md](holdout.md) | 20 câu mới, chỉ dùng để chấm bản cuối |
| [skill-gan-giong/](skill-gan-giong/) | Skill đọc kết quả `.jtl`, cài cùng để thử gọi nhầm |
| [app/](app/) | Bản thu nhỏ của BookRoom cho agent làm việc |
| [run.py](run.py), [validate.py](validate.py) | Code chạy agent và code chấm |
| [outputs/claude-code/](outputs/claude-code/), [run.log](run.log) | Output gốc và log của 182 phiên |

## Cách chạy (Python 3, không cần thư viện ngoài)
1. Cài Claude Code và đăng nhập gói Claude, không cần API key. Máy không tìm thấy lệnh `claude` thì copy `.env.example` thành `.env` và điền `CLAUDE_EXE`. Không commit `.env`.
2. Chạy:
   ```bash
   python run.py        # dev với 3 bản, holdout với v3, thêm --resume để chạy tiếp khi bị dừng
   python validate.py   # chấm output đã nộp, không cần đăng nhập
   ```

Mỗi câu là một phiên mới, không có đáp án. Agent chỉ được gọi skill và đọc file. Skill `bookroom-code-review` lấy từ thư mục bài S01, nên cần giữ thư mục đó ở cạnh.

## Cách làm
1. **Viết v1 và v2, chạy trên dev.** v1 chỉ có một câu ngắn, v2 thêm "dùng khi nào". 12 câu đầu quá dễ, bản nào cũng đúng hết, nên thêm 12 câu khó hơn.
2. **Viết v3 theo các lỗi trên dev.** Thêm "không dùng khi nào", cách người dùng hay hỏi và yêu cầu gọi skill trước.
3. **Chấm v3 trên holdout.** Chưa đạt thì chuyển bộ câu đó vào dev, sửa mô tả, viết bộ câu mới rồi chấm lại. Lỗi của từng lần nằm ở cuối [ket-qua.md](ket-qua.md).
4. **Chạy lại toàn bộ dev với bản v3 cuối,** để chắc chỗ sửa mới không làm hỏng câu cũ.

## Bảng so sánh

| | v1 | v2 | v3 |
|---|---|---|---|
| Mô tả có | Làm gì | Làm gì, dùng khi nào | Làm gì, dùng khi nào, không dùng khi nào |
| Dev, chọn đúng skill | 38/54 | 40/54 | **54/54** |
| Dev, precision | 13/14 | 15/15 | **27/27** |
| Dev, recall | 13/27 | 15/27 | **27/27** |
| **Holdout**, chọn đúng skill | không chạy | không chạy | **20/20** |
| Holdout, precision | không chạy | không chạy | **10/10** |
| Holdout, recall | không chạy | không chạy | **10/10** |

v3 được sửa theo các câu dev nên điểm dev của nó có lợi thế hơn v1 và v2.

## Đối chiếu với đề

| Yêu cầu | Kết quả |
|---|---|
| Mô tả có làm gì, dùng khi nào, không dùng khi nào | Đạt, 884 ký tự |
| Ít nhất 20 câu thử, có câu nên và không nên gọi | Đạt, 74 câu, mỗi loại một nửa |
| Im lặng với câu không liên quan | Đạt, v3 không bị gọi ở câu nào trong 37 câu không nên gọi |
| Precision và recall từ 90% trên holdout | Đạt, 10/10 và 10/10 |
| Chọn đúng skill nhiều hơn bản đầu | Đạt, 54/54 so với 38/54 trên dev |

## Hạn chế
- **v3 phải chấm bốn lần mới đạt.** Lần cuối, holdout tăng từ 10 lên 20 câu để một câu sai không quyết định cả kết quả, và chỉ chấm v3 cho đỡ tốn lượt chạy.
- **Mỗi câu chạy 1 lần,** nên chưa biết chạy lại có ra giống vậy không. Câu hỏi kiểu lạ vẫn có thể bị sót.
- **Câu thử do người viết mô tả soạn**, chưa có câu của người dùng thật.
- **Tên skill cũng giúp agent chọn đúng.** v1 rất ngắn mà vẫn đúng 38/54, một phần vì tên `jmeter-plan-review` đã nói rõ việc.
- **Kết quả này chỉ tính cho Claude Haiku** và ba skill đang cài. Thêm skill mới thì nên chạy lại.
