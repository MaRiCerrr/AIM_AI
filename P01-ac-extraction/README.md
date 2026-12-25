# P01 · Instruction & context design — Trích acceptance criteria ra JSON

## Bối cảnh
Team QA mất nhiều thời gian đọc ticket để tách acceptance criteria (AC) trước khi viết test case. Mỗi ticket viết một kiểu: có ticket ghi AC thành gạch đầu dòng, có ticket để AC lẫn trong đoạn mô tả, có ticket không có AC.

## Việc cần làm
Viết prompt (system + user) để model đọc mô tả một ticket và trả về AC dạng JSON theo schema:

```json
{
  "ticket_id": "string",
  "criteria": [
    { "id": "AC-1", "given": "string hoặc null", "when": "string", "then": "string", "source_quote": "string" }
  ],
  "missing_info": ["string"]
}
```

## Yêu cầu
1. Tách rõ system prompt, chỉ dẫn, dữ liệu ticket và ví dụ bằng thẻ XML.
2. Mỗi ràng buộc trong chỉ dẫn phải nêu lý do (vì sao cần ràng buộc đó).
3. Không bịa AC: mỗi criterion có `source_quote` trích **nguyên văn** từ ticket. Ticket không có AC thì `criteria` rỗng và ghi lý do vào `missing_info`.
4. Output chỉ là JSON hợp lệ đúng schema, không kèm lời giải thích.
5. Mỗi ticket một lần gọi model. Không dùng tool hay agent.

## Dữ liệu test (`tickets/`)
| Ticket | Tình huống |
|---|---|
| BR-101 | AC rõ, dạng gạch đầu dòng |
| BR-102 | AC lẫn trong đoạn mô tả, có câu hỏi chưa chốt |
| BR-103 | Không có AC |
| BR-104 | AC chính thức mâu thuẫn với comment của PO |
| BR-105 | Ticket trộn tiếng Anh và tiếng Việt |

Mentor có thể chấm thêm bằng ticket ẩn không có trong repo — đừng viết prompt chỉ để khớp 5 ticket này.

## Bạn làm gì
- Viết `prompt/system.md` (đã có khung). Có thể sửa `prompt/user_template.md` nếu cần, giữ `{ticket_id}` và `{ticket_text}`.
- Không sửa `tickets/`, `validate.py`.

## Cách chạy (Python 3, không cần thư viện ngoài)
1. Copy `.env.example` thành `.env`, điền `ANTHROPIC_API_KEY` **hoặc** `GEMINI_API_KEY`. Không commit `.env`.
2. Chạy:
   ```bash
   python run.py                       # Claude
   python run.py --provider gemini     # Gemini (xem model: --list-models)
   python validate.py outputs/claude/  # hoặc outputs/gemini/
   ```
3. Sửa prompt đến khi `validate.py` đạt 5/5, ghi lại các lần sửa trong `NOTES.md`.

> Gemini gói miễn phí: Google có thể dùng dữ liệu gửi lên để cải thiện sản phẩm. Chỉ dùng ticket trong repo (giả lập), không dán ticket thật của dự án.

## Nộp bài
Tạo nhánh `submit/<github-username>/P01`, commit:
- `prompt/system.md` (và `user_template.md` nếu có sửa)
- `outputs/<provider>/*.json` — 5 output chạy thật (dùng `git add -f outputs/` vì thư mục bị `.gitignore`)
- `run.log`  (dùng `git add -f run.log`)
- `NOTES.md` đã điền

Mở Pull Request vào `main`, tiêu đề `P01 - <tên bạn>`, dán link PR lên AIM.

## Tự kiểm trước khi nộp
- [ ] Tách rõ system prompt, chỉ dẫn và dữ liệu, ví dụ bằng thẻ XML
- [ ] Chỉ dẫn cụ thể, kiểm được và có nêu lý do của từng ràng buộc
- [ ] Không bịa AC: mỗi criterion có `source_quote` nguyên văn; ticket không có AC thì `criteria` rỗng
- [ ] 5/5 output là JSON hợp lệ đúng schema (`validate.py` đạt)
