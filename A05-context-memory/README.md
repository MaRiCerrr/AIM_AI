# A05 · Context engineering & memory: agent đọc 8 log CI

- **Module:** [Agent](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4)
- **Model:** Gemini 3.5 Flash-Lite
- **Trạng thái:** Chưa nộp

## Ghi chú nộp bài
Em cho một agent đọc 8 log CI (mỗi log khoảng 8.500 token) và chạy hai lần: không dọn gì, và có dọn khi ngữ cảnh dự kiến đạt 75% của cửa sổ làm việc giả định 32.000 token. Dọn là viết lại ngữ cảnh: giữ đề bài, lời nhắc mục tiêu kèm `NOTES.md` và lượt đang làm, bỏ mọi kết quả tool cũ. Token vào lớn nhất giảm từ 70.202 (vượt cửa sổ) xuống 18.313, tổng token vào giảm từ 702.887 xuống 236.790 (−66%), và câu trả lời vẫn đúng hết (22/22 kiểm tra) vì kết quả từng log đã nằm trong `NOTES.md`. Phần đầu (system prompt, tool, đề bài) giống hệt ở mọi lượt nên cache prefix dùng được. Hạn chế: mỗi chế độ mới chạy một lần, cửa sổ 32.000 là giả định (model thật lớn hơn nhiều), các lần dọn rơi vào 83 đến 84% do mỗi lần đọc log nhảy 8.500 token, và phần token không qua cache của chế độ có dọn cao hơn khoảng 19%.

## Đề bài
Chọn phần thông tin ít nhất mà đủ cho mỗi bước, nộp bản ghi số token trước và sau khi dọn ngữ cảnh. Chi tiết và cách đánh giá ở [DE-BAI.md](DE-BAI.md).

## Bài nộp

| Cần nộp | Ở đâu |
|---|---|
| **Bản ghi số token trước và sau khi dọn** | [so-token.md](so-token.md) |
| Log từng lượt, không dọn | [log-khong-don.md](log-khong-don.md) |
| Log từng lượt, có dọn | [log-co-don.md](log-co-don.md) |

## Đối chiếu yêu cầu

| Yêu cầu | Trong bài |
|---|---|
| Chỉ nạp nội dung khi cần, bỏ kết quả tool đã cũ | `compact()` trong [agent.py](agent.py) xoá kết quả `read_file` cũ khi vượt ngân sách. Token đo ở [so-token.md](so-token.md) |
| Quyết định quan trọng nằm trong file | Mỗi log được ghi vào `NOTES.md` bằng `write_note` ngay khi xong. Sau mỗi lần dọn, harness đưa lại `NOTES.md` cho model. Câu trả lời cuối lấy từ đó |
| DoD mục 2 | Tiến độ nằm trong `NOTES.md`, ngữ cảnh đã dọn vẫn tiếp tục được |
| DoD mục 10 | Dọn khi ngữ cảnh dự kiến đạt 75% cửa sổ (thực tế 83 đến 84%), bỏ kết quả tool cũ, phần đầu ổn định (một mã băm ở cả 19 lượt), đo cache ở [so-token.md](so-token.md). Mỗi điều kiện có kiểm bằng code |
| DoD mục 13 (`AG 08`) | Bộ nhớ dài hạn [long_term_memory.py](long_term_memory.py) đã nối trực tiếp vào vòng lặp agent [agent.py](agent.py) (`enable_long_term_memory=True`). `tenant_id` và `user_id` **bị loại khỏi tool schema** — harness tự gán ở runtime và từ chối nếu model cố truyền đè. Cập nhật tại chỗ theo `key` (`version` tăng, không nối đuôi), bắt buộc `source` + `date` (ISO `YYYY-MM-DD`, ngày sai như `2026-13-45` trả về lỗi JSON thay vì văng exception), chặn cứng credential/secret trên cả `key`, `value` và `source` (gồm `github_token`, `sk-...`, `Mật khẩu là...`). Kiểm thử offline **8/8 đạt** ở [test_long_term_memory.py](test_long_term_memory.py) |

## Cách chạy
Cần Python 3.11 trở lên và `GEMINI_API_KEY` (biến môi trường, hoặc `../P01-ac-extraction/.env`). Mỗi lần chạy tính vào hạn mức Gemini miễn phí, mất khoảng 5 phút.

```bash
python tao_du_lieu.py     # tạo lại 8 log và dap-an.json (cố định seed)
python chay_thu.py        # chạy cả hai chế độ, ghi log-*.md và run-*.json
python chay_thu.py co-don # chỉ chạy một chế độ
```

[gemini.py](gemini.py) gọi API, [agent.py](agent.py) là vòng lặp và việc dọn ngữ cảnh, [chay_thu.py](chay_thu.py) chạy và chấm, [du-lieu/](du-lieu/) là 8 log, `dap-an.json` chỉ dùng để chấm.

## Phạm vi
- Log là dữ liệu giả lập, lỗi nằm sâu giữa các dòng nhiễu.
- Mỗi chế độ chạy một lần, chưa đo độ ổn định qua nhiều lượt.
- Việc dọn do code quyết định, model không tự quyết.
- Cửa sổ 32.000 token là giới hạn giả định cho thí nghiệm. Số tiền thật phụ thuộc bảng giá cache của model.
- `NOTES.md` nằm trong bộ nhớ lúc chạy, bản cuối được chép vào từng file log.
