# Kết quả từng case

Chạy ngày 25/12/2026 bằng Claude Haiku. Mỗi lần chạy là một phiên mới, nhận cả tập cùng lúc và không được đưa đáp án. Nhãn in đậm là câu sai.

## Tập dev, mỗi bản chạy 1 lần

| Mã | Đáp án | v1 | v2 | v3 |
|---|---|---|---|---|
| D01 | backend | backend | backend | backend |
| D02 | backend | **data** | **data** | backend |
| D03 | data | data | data | data |
| D04 | not_a_bug | not_a_bug | not_a_bug | not_a_bug |
| D05 | data | data | data | data |
| D06 | backend | backend | backend | backend |
| D07 | backend | backend | backend | backend |
| D08 | ui | ui | ui | ui |
| D09 | data | data | data | data |
| D10 | ui | ui | ui | ui |
| D11 | backend | backend | backend | backend |
| D12 | need_info | need_info | need_info | need_info |
| D13 | backend | **data** | **data** | backend |
| D14 | data | data | data | data |
| D15 | need_info | need_info | need_info | need_info |
| D16 | ui | **backend** | ui | ui |
| D17 | not_a_bug | not_a_bug | not_a_bug | not_a_bug |
| D18 | backend | backend | backend | backend |
| D19 | ui | ui | ui | ui |
| D20 | backend | **data** | **data** | backend |
| D21 | data | data | data | data |
| D22 | not_a_bug | **backend** | not_a_bug | **backend** |
| D23 | need_info | need_info | need_info | need_info |
| D24 | not_a_bug | not_a_bug | not_a_bug | not_a_bug |
| D25 | ui | ui | ui | ui |
| D26 | ui | ui | ui | ui |
| D27 | data | data | data | data |
| D28 | ui | ui | ui | ui |
| D29 | need_info | need_info | need_info | need_info |
| D30 | data | data | data | data |
| D31 | backend | backend | backend | backend |
| D32 | not_a_bug | not_a_bug | not_a_bug | not_a_bug |
| D33 | need_info | need_info | need_info | need_info |
| D34 | data | data | data | data |
| D35 | need_info | need_info | need_info | need_info |
| D36 | not_a_bug | not_a_bug | not_a_bug | not_a_bug |
| D37 | data | data | data | data |
| D38 | backend | backend | backend | backend |
| D39 | backend | backend | backend | backend |
| D40 | ui | ui | ui | ui |

## Tập holdout, mỗi bản chạy 3 lần

Mỗi ô là số lần đúng trên 3 lần chạy.

| Mã | Đáp án | v1 | v2 | v3 |
|---|---|---|---|---|
| H01 | backend | 3/3 | 3/3 | 3/3 |
| H02 | data | 3/3 | 3/3 | 3/3 |
| H03 | backend | 3/3 | 3/3 | 3/3 |
| H04 | backend | 3/3 | 3/3 | 3/3 |
| H05 | not_a_bug | 3/3 | 3/3 | 3/3 |
| H06 | need_info | 3/3 | 3/3 | 3/3 |
| H07 | need_info | 3/3 | 3/3 | 3/3 |
| H08 | ui | 3/3 | 3/3 | 3/3 |
| H09 | ui | 3/3 | 3/3 | 3/3 |
| H10 | not_a_bug | 3/3 | 3/3 | 3/3 |
| H11 | data | 3/3 | 3/3 | 3/3 |
| H12 | ui | 3/3 | 3/3 | 3/3 |
| H13 | not_a_bug | 3/3 | 3/3 | 3/3 |
| H14 | backend | **1/3** | **2/3** | 3/3 |
| H15 | not_a_bug | 3/3 | 3/3 | 3/3 |
| H16 | ui | 3/3 | 3/3 | 3/3 |
| H17 | need_info | 3/3 | 3/3 | 3/3 |
| H18 | data | 3/3 | 3/3 | 3/3 |
| H19 | data | 3/3 | 3/3 | 3/3 |
| H20 | need_info | 3/3 | 3/3 | 3/3 |
