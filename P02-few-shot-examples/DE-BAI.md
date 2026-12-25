# P02 · Few-shot examples — Phân loại bug report

Đề tự soạn, dựa trên phần P02 của [roadmap Prompting](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m1) và lab P02 trong slide Bài 1.

## Bối cảnh
Team QA của app đặt phòng họp BookRoom nhận bug report từ nhiều người, mỗi người viết một kiểu. Có report nêu rõ lỗi API, có report gộp nhiều lỗi, có report chỉ ghi "Không đặt được phòng". Khi nhờ model phân loại, những report dễ nhầm có lúc ra nhãn này, có lúc ra nhãn khác.

## Việc cần làm
Viết prompt để model đọc một danh sách bug report và trả về mỗi report một dòng JSON:

```json
{"id": "string", "label": "ui | backend | data | not_a_bug | need_info", "reason": "string"}
```

Sau đó thêm ví dụ vào prompt và đo xem ví dụ có giúp kết quả đúng và ổn định hơn không.

| Nhãn | Khi nào dùng |
|---|---|
| `ui` | Sai ở phần hiển thị hoặc thao tác |
| `backend` | Server xử lý sai, bản ghi nào cũng bị |
| `data` | Chỉ một vài bản ghi lưu sai |
| `not_a_bug` | Góp ý, câu hỏi, app chạy đúng quy định |
| `need_info` | Chưa nói rõ hiện tượng, phải hỏi lại |

## Yêu cầu
1. Có ít nhất hai phiên bản prompt: một bản không có ví dụ để làm mốc, một bản có 3 đến 5 ví dụ.
2. Mỗi ví dụ nằm trong thẻ `<example>`, tách khỏi phần chỉ dẫn, output đúng hệt định dạng cần nhận.
3. Ví dụ phải đa dạng: có case bình thường, case thiếu thông tin và case trông giống nhau nhưng khác nhãn.
4. Không lấy ví dụ từ dữ liệu test, vì model sẽ thấy trước đáp án và điểm bị cao giả.
5. Mọi phiên bản chạy trên cùng dữ liệu, cùng model. Chỉ sửa prompt theo lỗi trên tập dev, không sửa theo holdout.

## Dữ liệu test
| Tập | Số case | Dùng để |
|---|---|---|
| `dev.md` | 40 | Xem lỗi và sửa prompt |
| `holdout.md` | 20, mỗi nhãn 4 case | Chấm cuối, giữ cố định |

## Cách làm
1. Viết prompt v1 không có ví dụ, chạy trên dev.
2. Thêm 3 đến 5 ví dụ thành v2, chạy lại trên dev.
3. Xem các case sai trên dev, sửa ví dụ thành v3.
4. Chốt prompt, chạy mọi phiên bản trên holdout, mỗi bản 3 lần. Mỗi lần dùng một phiên mới và không đưa đáp án.
5. Ghi điểm vào bảng so sánh.

## Expected outcome
Prompt có ví dụ phân loại bug report đúng và ổn định hơn prompt không có ví dụ, có số liệu chứng minh.

| Kết quả cần đạt | Cách kiểm tra |
|---|---|
| Output đúng định dạng | Ít nhất 90% dòng JSON hợp lệ trên cả dev và holdout |
| Ví dụ có ích | Bản có ví dụ đúng nhiều hơn bản không có ví dụ trên holdout |
| Kết quả ổn định | Bản cuối cho cùng một nhãn ở cả 3 lần chạy holdout |
| So sánh công bằng | Holdout không đổi giữa các phiên bản, ví dụ không trùng dữ liệu test |

## Nộp bài
- Prompt có ví dụ và các phiên bản trước đó
- Tập holdout
- Bảng so sánh ít nhất hai phiên bản
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
