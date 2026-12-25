# Kết quả từng case

Chạy ngày 25/12/2026 bằng Claude Haiku. Mỗi lần chạy là một phiên mới, nhận cả tập cùng lúc và không được đưa đáp án. Mỗi ô là số lần đúng trên số lần chạy, kèm nhãn trả lời sai nếu có.

## Tập dev, v1 và v2 chạy 1 lần, v3 chạy 3 lần

| Mã | Đáp án | v1 | v2 | v3 |
|---|---|---|---|---|
| D01 | backend | **0/1** (ui) | **0/1** (ui) | 3/3 |
| D02 | backend | **0/1** (data) | **0/1** (data) | 3/3 |
| D03 | data | 1/1 | 1/1 | 3/3 |
| D04 | not_a_bug | 1/1 | 1/1 | 3/3 |
| D05 | data | 1/1 | 1/1 | 3/3 |
| D06 | backend | **0/1** (ui) | **0/1** (ui) | 3/3 |
| D07 | backend | **0/1** (data) | **0/1** (data) | 3/3 |
| D08 | ui | 1/1 | 1/1 | 3/3 |
| D09 | data | 1/1 | 1/1 | 3/3 |
| D10 | ui | 1/1 | 1/1 | 3/3 |
| D11 | backend | **0/1** (data) | **0/1** (data) | **2/3** (data) |
| D12 | need_info | 1/1 | 1/1 | 3/3 |
| D13 | backend | **0/1** (data) | **0/1** (data) | 3/3 |
| D14 | data | 1/1 | 1/1 | 3/3 |
| D15 | need_info | 1/1 | 1/1 | 3/3 |
| D16 | ui | 1/1 | 1/1 | 3/3 |
| D17 | not_a_bug | 1/1 | 1/1 | 3/3 |
| D18 | backend | **0/1** (data) | **0/1** (data) | **1/3** (data) |
| D19 | ui | 1/1 | 1/1 | 3/3 |
| D20 | backend | **0/1** (data) | **0/1** (data) | 3/3 |
| D21 | data | 1/1 | 1/1 | 3/3 |
| D22 | not_a_bug | **0/1** (backend) | **0/1** (backend) | **2/3** (backend) |
| D23 | need_info | 1/1 | 1/1 | 3/3 |
| D24 | not_a_bug | **0/1** (backend) | **0/1** (backend) | **2/3** (backend) |
| D25 | ui | 1/1 | 1/1 | 3/3 |
| D26 | ui | 1/1 | 1/1 | 3/3 |
| D27 | data | 1/1 | 1/1 | 3/3 |
| D28 | ui | 1/1 | 1/1 | 3/3 |
| D29 | need_info | 1/1 | 1/1 | 3/3 |
| D30 | data | 1/1 | 1/1 | 3/3 |
| D31 | backend | 1/1 | 1/1 | 3/3 |
| D32 | not_a_bug | 1/1 | 1/1 | 3/3 |
| D33 | need_info | 1/1 | 1/1 | 3/3 |
| D34 | data | 1/1 | 1/1 | 3/3 |
| D35 | need_info | 1/1 | 1/1 | 3/3 |
| D36 | not_a_bug | **0/1** (backend) | **0/1** (backend) | **2/3** (backend) |
| D37 | data | 1/1 | 1/1 | 3/3 |
| D38 | backend | 1/1 | 1/1 | 3/3 |
| D39 | backend | 1/1 | 1/1 | 3/3 |
| D40 | ui | 1/1 | 1/1 | 3/3 |

## Tập holdout, mỗi bản chạy 3 lần

| Mã | Đáp án | v1 | v2 | v3 |
|---|---|---|---|---|
| H01 | backend | **1/3** (ui) | **1/3** (ui) | 3/3 |
| H02 | need_info | 3/3 | 3/3 | 3/3 |
| H03 | ui | 3/3 | 3/3 | 3/3 |
| H04 | backend | **0/3** (data) | **0/3** (data) | 3/3 |
| H05 | not_a_bug | 3/3 | 3/3 | 3/3 |
| H06 | data | 3/3 | 3/3 | 3/3 |
| H07 | need_info | **0/3** (backend) | **0/3** (backend) | 3/3 |
| H08 | need_info | 3/3 | 3/3 | 3/3 |
| H09 | backend | **0/3** (data) | **0/3** (data) | 3/3 |
| H10 | data | 3/3 | 3/3 | 3/3 |
| H11 | need_info | 3/3 | 3/3 | 3/3 |
| H12 | not_a_bug | 3/3 | 3/3 | 3/3 |
| H13 | backend | **0/3** (data) | **0/3** (data) | 3/3 |
| H14 | ui | 3/3 | 3/3 | 3/3 |
| H15 | not_a_bug | 3/3 | **2/3** (need_info) | 3/3 |
| H16 | data | 3/3 | 3/3 | 3/3 |
| H17 | data | 3/3 | 3/3 | 3/3 |
| H18 | ui | 3/3 | 3/3 | 3/3 |
| H19 | ui | 3/3 | 3/3 | 3/3 |
| H20 | not_a_bug | 3/3 | 3/3 | 3/3 |
