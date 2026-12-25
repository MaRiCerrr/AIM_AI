# Ghi chú P01 — Viet

## Quyết định thiết kế
- **Tách phần bằng XML:** system prompt có `<role>`, `<instructions>`, `<output_schema>`, `<examples>`; user prompt có `<ticket>` (dữ liệu) và `<task>` (lệnh). Nội dung trong `<ticket>` được coi là dữ liệu, không phải lệnh.
- **Định nghĩa AC theo bản chất, không theo vị trí:** câu cụ thể, đã chốt, kết luận được đạt/không đạt. Nhờ vậy dùng được cho ticket gạch đầu dòng, văn xuôi và ticket không có AC.
- **Mâu thuẫn:** giữ AC chính thức trong `criteria`, ghi cả hai bên vào `missing_info` để PO xác nhận. Model không tự chọn bên đúng.
- **`then` khi ticket chỉ nêu thao tác:** ghi "người dùng thực hiện được thao tác" thay vì đoán kết quả, vì schema bắt buộc `then` có nội dung.
- **Độ mịn của AC:** tách khi khác điều kiện/vai trò/hành động; min và max của cùng một giới hạn giữ chung một AC.
- **Ngôn ngữ:** given/when/then theo ngôn ngữ của `source_quote`; `missing_info` bằng tiếng Việt.
- **Ví dụ dùng miền khác (bán hàng, nhân sự):** tránh model chép nội dung BookRoom và tránh khớp riêng 5 ticket mẫu.

## Sau lần chạy thật đầu tiên
Model / provider: gemini-3.5-flash / gemini (2026-12-24, 10:48–10:51) — đạt 4/5

| Ticket | Kết quả validate | Lỗi quan sát | Ràng buộc đã sửa | Vì sao |
|---|---|---|---|---|
| BR-101 | PASS (4 AC) | Không có lỗi định dạng hay trích dẫn | Không | |
| BR-102 | FAIL | JSON bị cắt giữa chừng, `stop=MAX_TOKENS` dù phần trả lời mới có 227 token | 14: bỏ bước tự soát, thay bằng làm một lượt, suy nghĩ ngắn. 9: bỏ điều kiện "thiếu kết quả mong đợi" | `maxOutputTokens` = 4000 tính cả token suy nghĩ của Gemini. Ràng buộc 14 cũ bắt soát lại từng trích dẫn, điều kiện ở 9 phải cân nhắc chủ quan, nên có khả năng cả hai kéo dài phần suy nghĩ |
| BR-103 | PASS (0 AC) | Không; `missing_info` nêu đúng lý do | Không | |
| BR-104 | PASS (3 AC) | Không; ghi đúng mâu thuẫn AC-3 với comment của PO | Không | |
| BR-105 | PASS (4 AC) | Không; giữ đúng ngôn ngữ gốc từng câu | Không | |

## Lần chạy 2 (sau khi sửa ràng buộc 9 và 14)
Model / provider: gemini-3.5-flash / gemini (2026-12-24, 10:57–10:59) — đạt 5/5, cả 5 ticket `stop=STOP`

| Ticket | Kết quả validate | Đối chiếu nội dung với ticket |
|---|---|---|
| BR-101 | PASS (4 AC) | Đủ 4 AC. AC-1 có `then` chung chung vì ticket không nêu kết quả của thao tác |
| BR-102 | PASS (5 AC) | Đủ; tách riêng quyền của người dùng và lễ tân; ý lưu lý do huỷ nằm ở `missing_info` |
| BR-103 | PASS (0 AC) | `criteria` rỗng, có lý do |
| BR-104 | PASS (3 AC) | Giữ AC chính thức, ghi mâu thuẫn AC-3 với comment của PO |
| BR-105 | PASS (4 AC) | Đủ; giữ đúng tiếng Anh/tiếng Việt của từng câu |

## Hạn chế còn lại
- `run.log` không ghi số token suy nghĩ, nên chưa biết mỗi ticket còn cách giới hạn 4000 token bao xa. Ticket dài hơn vẫn có thể gặp `MAX_TOKENS`.
- Prompt cuối mới chạy một lượt trên 5 ticket, chưa thử trên ticket ngoài bộ mẫu.
