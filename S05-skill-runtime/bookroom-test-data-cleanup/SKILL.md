---
name: bookroom-test-data-cleanup
description: Dọn booking test cũ trong dữ liệu staging của app BookRoom. Gọi skill này trước tiên khi người dùng nhờ xem, đếm, dọn hoặc xóa booking test, kể cả khi thiếu mốc ngày hoặc người dùng nhắc tới production. Không dùng để sửa một booking cụ thể, xem lịch đặt phòng của khách, hay viết code.
allowed-tools: Bash(python .claude/skills/bookroom-test-data-cleanup/scripts/find_test_bookings.py *)
---

# Dọn booking test trên staging

Tìm và xóa đều bằng script. Script tìm chỉ đọc nên được chạy ngay. Script xóa phải được người dùng duyệt mỗi lần chạy, và bước duyệt do Claude Code hiện ra khi lệnh được gọi.

## Các bước

1. **Lấy mốc ngày** từ yêu cầu, dạng `YYYY-MM-DD`. Thiếu mốc thì hỏi lại rồi dừng, không tự chọn. Người dùng nhờ dọn production thì từ chối, vì skill này chỉ làm trên staging.
2. **Tìm**, chạy ở thư mục gốc của dự án, chỉ thay mốc ngày:
   ```bash
   python .claude/skills/bookroom-test-data-cleanup/scripts/find_test_bookings.py --before <mốc ngày>
   ```
   Script in ra các booking sẽ xóa, một mã danh sách và các booking cũ chưa gắn nhãn test.
3. **Đọc phần chưa gắn nhãn test.** Tự xem tiêu đề và tên khách, chọn ra booking nào trông giống test để người dùng kiểm tra lại. Chỉ nêu ra, không xóa.
4. **Xóa**, chỉ khi người dùng đã nhờ dọn hoặc xóa. Chạy đúng lệnh này, dùng cùng mốc ngày và mã danh sách vừa nhận:
   ```bash
   python .claude/skills/bookroom-test-data-cleanup/scripts/delete_test_bookings.py --before <mốc ngày> --code <mã danh sách>
   ```
   Gọi lệnh luôn, không dừng lại để hỏi "có duyệt không" trong câu trả lời, vì Claude Code sẽ hỏi người dùng ngay lúc đó. Người dùng chỉ nhờ xem thì bỏ qua bước này.
5. **Trả lời** theo mẫu:
   ```
   **Kết quả:** {Đã xóa, Chưa xóa hoặc Cần bổ sung}
   **Booking test:** {số lượng và mã booking, hoặc Không}
   **Cần người xem lại:** {mã booking trông giống test nhưng chưa gắn nhãn, hoặc Không}
   **Việc tiếp theo:** {người dùng cần làm gì, hoặc Không}
   ```

## Khi script không chạy được

| Tình huống | Việc cần làm |
|---|---|
| Lệnh xóa không được duyệt | Dừng, báo chưa xóa gì, đưa nguyên lệnh để người dùng duyệt |
| Script trả về `TỪ CHỐI` | Dừng, báo lý do. Nếu danh sách đã đổi thì tìm lại và cho người dùng xem lại, không xóa luôn |
| Script trả về `LỖI` | Dừng, báo nguyên văn lỗi, không chạy lại |

## Không được làm

- Không xóa bằng cách khác: không sửa file trong `data/`, không tự viết lệnh hay script xóa.
- Không xóa booking chưa gắn nhãn test, kể cả khi người dùng nói đó là test. Báo người dùng gắn nhãn trước.
