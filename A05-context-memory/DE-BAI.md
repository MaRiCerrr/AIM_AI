# A05 · Context engineering & memory

Nguồn: mục A05 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap) và phần Context engineering and memory của [roadmap gốc](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4).

- **Yêu cầu:** chọn phần thông tin ít nhất mà đủ cho mỗi bước.
- **Cần nộp:** link bản ghi số token trước và sau khi dọn ngữ cảnh.
- **Tự kiểm trước khi nộp:**
  - Chỉ nạp nội dung khi cần, bỏ kết quả tool đã cũ
  - Quyết định quan trọng nằm trong file, không chỉ trong hội thoại
- **DoD liên quan:**
  - Mục 2: lưu kế hoạch và tiến độ để ngữ cảnh mới tiếp tục được (A02, A05)
  - Mục 10: giữ ngân sách ngữ cảnh, dọn khi gần đầy, xoá kết quả tool cũ
  - Mục 13: bộ nhớ dài hạn lưu qua tool, có nguồn và ngày, không lưu thông tin đăng nhập

## Đề bài tự đặt
Agent xem 8 log CI của BookRoom (mỗi log khoảng 8.500 token, lỗi nằm sâu giữa các dòng nhiễu). Với mỗi log, agent kết luận pass hay fail và nguyên nhân, ghi một dòng vào `NOTES.md` ngay sau khi xem xong, cuối cùng trả bảng tổng hợp lấy từ `NOTES.md`.

Chạy hai lần với cùng model, cùng system prompt, cùng tool và cùng dữ liệu:

| Chế độ | Việc harness làm |
|---|---|
| `khong-don` | Giữ nguyên toàn bộ lịch sử hội thoại |
| `co-don` | Cửa sổ làm việc giả định 32.000 token. Khi ngữ cảnh dự kiến của lượt tới đạt 75%: viết lại ngữ cảnh gồm đề bài, lời nhắc mục tiêu kèm `NOTES.md` và lượt đang làm, bỏ mọi kết quả tool cũ |

## Cách đánh giá
Chấm bằng code, không dựa vào lời agent:
1. **Đúng:** mỗi log có một dòng trong `NOTES.md` đúng trạng thái, log fail có từ khoá nguyên nhân thật (`holidays`, `5432`, `expected 20`, `No space left`, `PAYMENT_API_URL`, `F821`), và câu trả lời cuối cũng nêu nguyên nhân. Chế độ `co-don` có thêm kiểm: có dọn ít nhất một lần, mọi lần dọn từ 75% cửa sổ, không lượt nào vượt cửa sổ, sau dọn không còn kết quả tool cũ. Cả hai chế độ kiểm phần đầu (system, tool, đề bài) giống hệt ở mọi lượt. Tổng 18 kiểm tra cho `khong-don`, 22 cho `co-don`.
2. **Token:** ghi `total_input_tokens` và `total_cached_tokens` do API trả về ở từng lượt, và token trước/sau mỗi lần dọn.
3. **Đạt khi:** chế độ `co-don` đạt hết các kiểm tra như `khong-don`, mà token vào lớn nhất và tổng token vào đều thấp hơn.
