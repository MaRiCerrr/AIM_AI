# Chọn mức suy luận cho từng việc

Chạy ngày 25/12/2026 bằng Claude Haiku ở ba mức effort: low, medium, high. Prompt, bộ ca và model giữ nguyên, chỉ đổi effort. Output gốc nằm trong [output-effort.json](output-effort.json).

## Kết quả trên dev

| Việc | Prompt | low | medium | high |
|---|---|---|---|---|
| Đọc ticket (13 ca, mỗi ca 1 lần) | [v3 của P03](prompt-v3.md) | **13/13** | 13/13 | 13/13 |
| Phân loại bug (40 case, chạy 3 lần) | v3 cũ của P02 | 35, 38, 36 | 38, 36, 40 | **39, 39, 39** |
| Phân loại bug, cộng 3 lần | | 109/120 (91%) | 114/120 (95%) | **117/120 (98%)** |

Thời gian trung vị của một phiên, gồm cả lúc đọc và ghi file:

| Việc | low | medium | high |
|---|---|---|---|
| Đọc ticket, mỗi phiên 1 ticket | 7,9 giây | 8,5 giây | 10,0 giây |
| Phân loại bug, mỗi phiên 40 case | 25 giây | 31 giây | 42 giây |

## Mức được chọn

| Việc | Chọn | Vì sao | Chạy lại trên holdout |
|---|---|---|---|
| Đọc ticket | low | Ba mức đúng như nhau, low nhanh nhất | 13/13 |
| Phân loại bug | high | Đúng nhiều nhất và cả ba lần đều 39/40. low và medium có lần sai cùng lúc D22, D24, D36 | 20/20 |

Mức effort được chọn theo dev. Holdout chỉ chạy một lần với mức đã chọn để kiểm lại.

**Cập nhật 26/12/2026:** các số trên đo với v3 cũ của P02 ([bản lúc đó](https://github.com/MaRiCerrr/AIM_AI/blob/73feaee/P02-few-shot-examples/prompt-v3.md)). v3 hiện tại đã sửa ví dụ và được đo lại trên dev, mỗi mức 3 lần: mức mặc định đúng 120/120, `high` đúng 117/120. Vì vậy P02 hiện chạy ở mức mặc định.

## Thẻ `<thinking>` và `<answer>`
Cả hai prompt đều không dùng. Output được code đọc thẳng nên thêm phần suy luận vào sẽ làm hỏng JSON. Khi cần kiểm lại vì sao model trả lời như vậy thì đã có `evidence` (đọc ticket) và `reason` (phân loại bug).

## Hạn chế
- Phần đọc ticket đạt tối đa ở cả ba mức, nên bộ ca này chưa đủ khó để thấy khác biệt. Mỗi ca cũng mới chạy một lần.
- Phần phân loại bug chênh nhau 8 câu trên 120, mới 3 lần chạy mỗi mức. Holdout của P02 trước đó đã đạt 60/60 nên không cho thấy high hơn các mức khác.
- Chạy trong Claude Code nên thời gian chỉ dùng để so sánh các mức với nhau, và chưa đo được số token suy luận.
