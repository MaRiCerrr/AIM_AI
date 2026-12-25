# P02 · Few-shot examples

- **Module:** [Prompting](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m1)
- **Trạng thái:** Chờ mentor duyệt

## Đề bài
Dùng ví dụ để output ổn định. Bài này phân loại bug report của app đặt phòng họp BookRoom, trả về JSON.

## Bài nộp
- **Prompt có ví dụ:** [prompt-v3.md](prompt-v3.md), có 5 ví dụ, mỗi nhãn một ví dụ.
- **Tập holdout:** [holdout.md](holdout.md), 20 case cố định. Ngoài ra có [dev.md](dev.md), 40 case để sửa prompt.
- **Bảng so sánh:** ở ngay dưới, chi tiết trong [ket-qua.md](ket-qua.md).

## Quy ước nhãn

| Nhãn | Khi nào dùng | Ví dụ |
|---|---|---|
| `ui` | Sai ở phần hiển thị hoặc thao tác | Nút Thanh toán bị banner che |
| `backend` | Server xử lý sai, bản ghi nào cũng bị | Sản phẩm nào đăng mới cũng bị lưu giá 0đ |
| `data` | Chỉ một vài bản ghi lưu sai | Chỉ áo AT05 có giá 0đ, áo khác vẫn đúng |
| `not_a_bug` | Góp ý, câu hỏi, app chạy đúng quy định | Mã giảm giá cần đơn từ 500k |
| `need_info` | Chưa nói rõ hiện tượng, phải hỏi lại | "Không mua hàng được" |

Nếu report gộp nhiều lỗi thì chọn lỗi làm người dùng không dùng được. Nếu người báo tự đoán nguyên nhân thì xét theo hiện tượng, không theo lời đoán.

## Bảng so sánh

| Phiên bản | Thay đổi | Dev | Holdout, 3 lần chạy | Tổng holdout |
|---|---|---|---|---|
| [v1](prompt-v1.md) | Chỉ có định nghĩa nhãn, không ví dụ | 35/40 | 19, 19, 20 trên 20 | 58/60 |
| [v2](prompt-v2.md) | Thêm 5 ví dụ, mỗi nhãn một ví dụ | 37/40 | 20, 19, 20 trên 20 | 59/60 |
| [v3](prompt-v3.md) | Sửa cặp ví dụ `backend` và `data` cho dễ phân biệt | 39/40 | 20, 20, 20 trên 20 | 60/60 |

Lần chạy nào cũng trả đúng định dạng JSON. Chỉ v3 cho nhãn giống nhau ở cả 3 lần chạy.

## Cách làm
1. Chạy v1 và v2 trên dev. Cả hai đều nhầm `backend` thành `data` khi bản ghi mới nào cũng bị lưu sai (D02, D13, D20).
2. Viết v3: đổi hai ví dụ thành một cặp dễ so. Cùng là giá 0đ, sản phẩm mới nào cũng bị thì là `backend`, chỉ một sản phẩm bị thì là `data`. v3 làm đúng cả ba case trên.
3. Chạy ba bản trên holdout, mỗi bản 3 lần, sau đó không sửa prompt nữa.

Ví dụ dùng app bán hàng, không lấy từ 60 case, để model không chép đáp án.

## Còn hạn chế
- Trên holdout, ba bản chỉ chênh nhau ở case H14, nên mức cải thiện còn nhỏ. Trên dev thì chênh rõ hơn, nhưng v3 được sửa theo chính lỗi của dev.
- v3 còn sai D22: người dùng họp xong sớm nhưng phòng vẫn báo bận tới hết giờ đã đặt.
