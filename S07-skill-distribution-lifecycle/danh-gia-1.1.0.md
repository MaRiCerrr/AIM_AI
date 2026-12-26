# Đánh giá bản 1.1.0

So bản 1.0.0 với 1.1.0 trên cùng 54 câu, cùng Claude Haiku. Hai bản chỉ khác phần mô tả, chính là v2 và v3 trong bài [S04](../S04-description-trigger-engineering/mo-ta.md). Số liệu lấy từ output đã chạy ở S04, không chạy lại.

| Tiêu chí | 1.0.0 | 1.1.0 |
|---|---|---|
| Chọn đúng skill | 40/54 | **54/54** |
| Precision: đã gọi thì gọi đúng | 15/15 | 27/27 |
| Recall: cần gọi thì có gọi | 15/27 | **27/27** |
| 20 câu mới, không dùng để sửa mô tả | không chạy | 20/20 |

Bản 1.1.0 sửa được cả 14 câu sai của bản 1.0.0 và không làm sai thêm câu nào. Ví dụ:

| Câu người dùng gõ | 1.0.0 | 1.1.0 |
|---|---|---|
| Kịch bản đặt phòng phải có điểm dừng, giờ có chưa? | Không gọi skill | Gọi skill |
| Timeout 10 giây trong tim-phong.jmx có ngắn quá không? | Không gọi skill | Gọi skill |

**Kết luận:** nên phát hành 1.1.0 và ngừng dùng 1.0.0.

Từng câu nằm ở [ket-qua.md của S04](../S04-description-trigger-engineering/ket-qua.md). Tính lại số liệu: chạy `python validate.py` trong thư mục S04.

## Hạn chế
- Mô tả 1.1.0 được sửa theo chính 54 câu này nên có lợi thế. 20 câu mới thì chỉ chạy với 1.1.0, chưa có số của 1.0.0 để so.
- Mỗi câu chạy 1 lần, chỉ với Claude Haiku.
