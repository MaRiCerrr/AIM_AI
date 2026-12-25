# P02 · Few-shot examples: phân loại bug report

- **Module:** [Prompting](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m1)
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Model:** Claude Haiku
- **Trạng thái:** Chờ mentor duyệt

## Tóm tắt
Bài này viết prompt phân loại bug report của app đặt phòng họp BookRoom vào 5 nhãn, rồi đo xem thêm ví dụ có giúp kết quả đúng và ổn định hơn không.

Bản cuối là [v3](prompt-v3.md), có 5 ví dụ nhắm vào những chỗ dễ nhầm. Trên holdout gồm các case khó, v3 đúng 60/60 và cho cùng một nhãn ở cả 3 lần chạy. v1 không có ví dụ đúng 46/60, v2 có 3 ví dụ đơn giản đúng 45/60. Như vậy, thêm ví dụ thôi chưa đủ, ví dụ phải đúng chỗ model hay nhầm thì mới có ích.

## Bài nộp

| File | Nội dung |
|---|---|
| [prompt-v1.md](prompt-v1.md) | Không có ví dụ, dùng làm mốc so sánh |
| [prompt-v2.md](prompt-v2.md) | v1 thêm 3 ví dụ đơn giản, dễ nhận ra nhãn |
| [prompt-v3.md](prompt-v3.md) | **Bản cuối**, 5 ví dụ nhắm vào chỗ dễ nhầm, `reason` nói rõ vì sao không chọn nhãn kia |
| [dev.md](dev.md) | 40 case để tìm lỗi và sửa prompt |
| [holdout.md](holdout.md) | 20 case cố định, mỗi nhãn 4 case, chỉ dùng để chấm |
| [ket-qua.md](ket-qua.md) | Kết quả của từng case |

Phần chỉ dẫn của ba prompt giống hệt nhau, chỉ khác phần ví dụ.

## Đầu ra
Mỗi report trả về một dòng JSON, ví dụ:

```json
{"id": "A3", "label": "data", "reason": "Chỉ một món lưu sai, không chọn backend vì các món khác vẫn đúng"}
```

## Cách làm
Cả ba bản chạy bằng Claude Haiku trên cùng dữ liệu.

1. **Viết v1 không có ví dụ, chạy trên dev.** v1 sai 11 case, chia thành ba nhóm:
   - Lỗi xảy ra với mọi bản ghi nhưng bị chọn là `data` thay vì `backend` (6 case).
   - Lỗi trong tin nhắn, thông báo do server gửi nhưng bị chọn là `ui` (2 case).
   - App giữ phòng đúng giờ đã đặt nhưng bị chọn là `backend` thay vì `not_a_bug` (3 case).
2. **Thêm 3 ví dụ đơn giản thành v2, chạy lại trên dev.** v2 sai đúng 11 case đó.
3. **Viết v3 theo các lỗi trên dev.** Ví dụ lấy bối cảnh app bán hàng để không trùng dữ liệu test:
   - A1: lỗi trong email do server gửi là `backend`.
   - A2 và A3: cùng là lưu nhầm mục, món nào cũng bị là `backend`, chỉ một món bị là `data`.
   - A4: đồ thuê được giữ tới hạn đã đặt dù khách dùng xong sớm, nên là `not_a_bug`.
   - A5: chỉ nói dữ liệu lỗi mà không nói hiện tượng, nên là `need_info`.
4. **Chốt prompt, chạy cả ba bản trên holdout,** mỗi bản 3 lần, mỗi lần một phiên mới và không đưa đáp án.
5. **Ghi điểm vào bảng so sánh.**

## Bảng so sánh

| | v1 | v2 | v3 |
|---|---|---|---|
| Đặc điểm | Không có ví dụ | 3 ví dụ cơ bản | 5 ví dụ cho các case dễ nhầm |
| Dev | 29/40 | 29/40 | 39, 39, 36 trên 40 (3 lần) |
| Holdout lần 1 | 15/20 | 16/20 | 20/20 |
| Holdout lần 2 | 16/20 | 15/20 | 20/20 |
| Holdout lần 3 | 15/20 | 14/20 | 20/20 |
| **Tổng holdout** | **46/60** | **45/60** | **60/60** |
| Case có cùng nhãn ở cả 3 lần | 19/20 | 18/20 | **20/20** |
| Dòng JSON hợp lệ | 100% | 100% | 100% |

Trên holdout, v1 và v2 sai H04, H07, H09, H13 ở cả 3 lần và sai H01 ở 2 trong 3 lần. v2 còn sai thêm H15 ở 1 lần. Đa số là chọn `data` cho lỗi mà bản ghi nào cũng bị. v3 đúng hết các case này.

## Đối chiếu với đề

| Yêu cầu | Kết quả |
|---|---|
| Có bản không ví dụ và bản có 3 đến 5 ví dụ | Đạt |
| Ví dụ nằm trong `<example>`, đúng định dạng output | Đạt |
| Ví dụ đa dạng | Đạt ở v3. A1 là case bình thường, A5 thiếu thông tin, A2 và A3 giống nhau nhưng khác nhãn |
| Ví dụ không lấy từ dữ liệu test | Đạt |
| Cùng dữ liệu, cùng model, chỉ sửa theo lỗi trên dev | Đạt |
| Ít nhất 90% dòng JSON hợp lệ | Đạt, 100% |
| Bản có ví dụ đúng nhiều hơn trên holdout | Đạt với v3, 60/60 so với 46/60. v2 thì không, 45/60 |
| Bản cuối cho cùng một nhãn ở 3 lần chạy holdout | Đạt, 20/20 case |
| Holdout không đổi giữa các phiên bản | Đạt |

## Hạn chế
- **Holdout cố ý chọn case khó.** Các case được viết theo những nhóm lỗi v1 mắc trên dev, cũng là những nhóm v3 có ví dụ. Vì vậy mức chênh này chỉ đúng với loại case đó. Trên tập holdout trước, dễ hơn, bản v3 cũ đúng 60/60 và v1 đúng 56/60.
- **v3 vẫn chưa ổn định trên dev.** D18 sai ở 2 trong 3 lần. Ở lần 3, v3 còn sai D11 và các case dùng phòng xong sớm (D22, D24, D36).
- **Số case còn ít.** 60 lượt chấm chỉ là 20 case lặp lại 3 lần.
- **Kết quả này chỉ tính cho Claude Haiku.** Model mạnh hơn có thể làm đúng mà không cần ví dụ.
- **Holdout đã được thay vài lần trong lúc làm bài** vì các tập trước quá dễ hoặc đã dùng để sửa prompt. Tập hiện tại được chốt đáp án trước khi chạy và chỉ chấm một lượt.
- **v3 không có ví dụ cho nhãn `ui`.** Các case `ui` trên dev và holdout vẫn đúng hết.
