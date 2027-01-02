---
name: jmeter-plan-review
description: Review kịch bản load test JMeter (file .jmx) của app BookRoom và báo lỗi cấu hình trước khi chạy. Dùng khi người dùng nhờ review, soát, kiểm tra (check) một test plan, hoặc hỏi một chi tiết bất kỳ trong kịch bản có đúng, đủ, cần thiết, hợp lý, an toàn không, ví dụ số user, ramp-up, điểm dừng, assertion, dữ liệu, token ghi trong file. Dùng cả khi câu hỏi ngắn, không nhắc JMeter hay không nói rõ file nào. Kịch bản tìm phòng và đặt phòng là file có sẵn trong repo, nên gọi skill trước rồi đọc file, đừng trả lời theo kiến thức chung kể cả khi thấy tự trả lời được. Không dùng khi người dùng nhờ thay đổi kịch bản (viết mới, thêm, đổi, xóa, chuyển đổi), dù có nhắc tên file hay chi tiết ở trên. Cũng không dùng để giải thích khái niệm load testing hay JMeter, giải thích file, cài đặt, viết tài liệu hay checklist, hoặc đọc kết quả sau khi chạy (file .jtl, dùng jmeter-result-report).
metadata:
  owner: MaRiCerrr
  version: "1.1.0"
---

# Review kịch bản JMeter

Đọc file `.jmx`, tìm lỗi cấu hình làm kết quả load test sai hoặc gây hại cho hệ thống. Chỉ review, không sửa file, không chạy test.

## Các bước

1. **Xác định file.** Người dùng không nói rõ thì tìm file `.jmx` trong dự án. Có nhiều file mà không đoán được từ câu hỏi thì hỏi lại.
2. **Đọc hết file**, đối chiếu từng mục:

   | Mục | Lỗi cần tìm |
   |---|---|
   | Thread group | Ramp-up bằng 0 với nhiều user, chạy vô hạn mà không đặt thời gian dừng |
   | Request | Trỏ thẳng vào production, thiếu timeout |
   | Assertion | Không kiểm status hay nội dung, nên API lỗi vẫn tính là đạt |
   | Timer | Không có thời gian nghỉ giữa các request, tải không giống người dùng thật |
   | Dữ liệu | Mọi user dùng chung một bộ dữ liệu, file CSV không tồn tại |
   | Bảo mật | Mật khẩu, token ghi thẳng trong file |

3. **Trả lời** theo mẫu:
   ```
   **Kết luận:** {Chạy được hoặc Cần sửa trước khi chạy}
   **File:** {đường dẫn}
   **Vấn đề:** {mỗi vấn đề một dòng: tên thành phần, sai gì, sửa thế nào. Không có thì ghi "Không tìm thấy vấn đề."}
   ```

Chỉ báo điều thấy được trong file. Người dùng chỉ hỏi một mục thì trả lời mục đó trước.
