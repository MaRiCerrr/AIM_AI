# S04 · Description & trigger engineering — Mô tả skill review kịch bản JMeter

Đề tự soạn, dựa trên phần S04 của [roadmap Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2) và yêu cầu nộp S04 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo roadmap:** viết mô tả để agent chọn đúng skill cho đúng việc. **Bài mẫu:** skill review file `.jmx` được gọi khi nhờ review thread group, im lặng khi được hỏi lý thuyết load testing.

## Bối cảnh
Team BookRoom dùng JMeter để load test chức năng đặt phòng và tìm phòng. Kịch bản hay sai những lỗi giống nhau, ví dụ thiếu assertion nên API lỗi vẫn tính là đạt, nên team đóng gói việc review kịch bản thành một skill. Dự án đã có sẵn hai skill gần giống: một skill đọc kết quả load test, một skill review code. Lúc chọn skill, agent chỉ thấy tên và mô tả của cả ba. Mô tả viết không rõ thì agent gọi nhầm, hoặc cần mà không gọi.

| Skill trong dự án | Dùng khi |
|---|---|
| `jmeter-plan-review` (skill của bài này) | Review kịch bản `.jmx` trước khi chạy |
| `jmeter-result-report` | Đọc kết quả `.jtl` sau khi chạy |
| `bookroom-code-review` (từ bài S01) | Review diff trước khi merge |

## Việc cần làm
Viết mô tả cho skill `jmeter-plan-review` theo công thức: làm gì, dùng khi nào, không dùng khi nào. Sau đó thử bằng câu hỏi thật để xem agent chọn skill nào.

## Yêu cầu
1. Mô tả nói rõ làm gì, dùng khi nào (loại file, động từ, cách người dùng hay hỏi), không dùng khi nào vì có skill gần giống. Tối đa 1.024 ký tự.
2. Có ít nhất 20 câu thử có nhãn, gồm câu nên gọi và câu không nên gọi.
3. Trong nhóm không nên gọi phải có câu hỏi lý thuyết load testing và câu thuộc về skill gần giống.
4. So ít nhất hai phiên bản mô tả. Các bản chỉ khác nhau phần mô tả, chạy cùng câu hỏi, cùng model.
5. Chỉ sửa mô tả theo lỗi trên tập dev, không sửa theo holdout.

## Dữ liệu test
| Tập | Nội dung | Dùng để |
|---|---|---|
| `dev.md` | 54 câu: 27 câu nên gọi, 27 câu không nên | Xem lỗi và sửa mô tả |
| `holdout.md` | 20 câu: 10 câu nên gọi, 10 câu không nên | Chấm cuối, giữ cố định |
| `app/` | Bản thu nhỏ của BookRoom: 2 kịch bản `.jmx`, 1 file kết quả `.jtl`, 1 diff | Cho agent làm việc |

## Cách làm
1. Viết v1 chỉ có một câu ngắn, v2 thêm "dùng khi nào". Chạy trên dev.
2. Viết v3 theo các lỗi trên dev, thêm cách người dùng hay hỏi và phần "không dùng khi nào".
3. Chốt mô tả, chạy v3 trên holdout, mỗi câu một phiên mới. Chưa đạt thì chuyển holdout đó vào dev, sửa tiếp và chấm lại bằng câu mới. Chạy bằng `run.py`, chấm bằng `validate.py`.

## Expected outcome
Agent gọi skill đúng lúc và im lặng với câu không liên quan, có số liệu chứng minh.

| Kết quả cần đạt | Cách kiểm tra |
|---|---|
| Mô tả đủ ba phần | `validate.py` và đọc lại |
| Im lặng với câu không liên quan | v3 không được gọi ở câu nào không nên gọi trên holdout |
| Gọi đúng lúc | Precision và recall của v3 trên holdout từ 90% trở lên |
| Mô tả tốt hơn bản đầu | v3 chọn đúng skill nhiều hơn v1 trên dev |

Precision là trong những lần gọi skill, bao nhiêu lần gọi đúng. Recall là trong những lần cần gọi, bao nhiêu lần có gọi.

## Đối chiếu với roadmap
| Roadmap và AIM yêu cầu | Trong đề này |
|---|---|
| Mô tả có làm gì, dùng khi nào, không dùng khi nào nếu có skill gần giống | Yêu cầu 1 |
| Agent chọn skill bằng cách so câu hỏi với mô tả của mọi skill | Bối cảnh, 3 skill cài cùng lúc |
| Bài mẫu: im lặng khi hỏi lý thuyết load testing | Yêu cầu 3 |
| Danh sách câu hỏi đã thử, skill có kích hoạt không | Dữ liệu test, `ket-qua.md` |
| Precision, recall trên ít nhất 20 câu có nhãn | Yêu cầu 2, bảng Expected outcome |

## Nộp bài
- Mô tả của skill và các bản trước đó
- Danh sách câu hỏi đã thử, kèm skill có được gọi hay không
- Bảng so sánh các bản mô tả
- Code chạy, code chấm và output gốc
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
