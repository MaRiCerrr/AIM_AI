# Mô tả của skill `jmeter-plan-review`

Ba bản chỉ khác nhau phần `description`, phần thân của skill giống hệt nhau. `run.py` đọc mô tả từ bảng này rồi thay vào `SKILL.md` khi chạy. Bản nộp là v3, trùng với mô tả trong [SKILL.md](jmeter-plan-review/SKILL.md).

| Bản | Mô tả |
|---|---|
| v1 | Hỗ trợ load testing bằng JMeter cho app BookRoom. |
| v2 | Review kịch bản load test JMeter của app BookRoom. Dùng khi người dùng nhờ review, soát hoặc kiểm tra file .jmx, test plan hay thread group trước khi chạy. |
| v3 | Review kịch bản load test JMeter (file .jmx) của app BookRoom và báo lỗi cấu hình trước khi chạy. Dùng khi người dùng nhờ review, soát, kiểm tra (check) một test plan, hoặc hỏi một chi tiết bất kỳ trong kịch bản có đúng, đủ, cần thiết, hợp lý, an toàn không, ví dụ số user, ramp-up, điểm dừng, assertion, dữ liệu, token ghi trong file. Dùng cả khi câu hỏi ngắn, không nhắc JMeter hay không nói rõ file nào. Kịch bản tìm phòng và đặt phòng là file có sẵn trong repo, nên gọi skill trước rồi đọc file, đừng trả lời theo kiến thức chung kể cả khi thấy tự trả lời được. Không dùng khi người dùng nhờ thay đổi kịch bản (viết mới, thêm, đổi, xóa, chuyển đổi), dù có nhắc tên file hay chi tiết ở trên. Cũng không dùng để giải thích khái niệm load testing hay JMeter, giải thích file, cài đặt, viết tài liệu hay checklist, hoặc đọc kết quả sau khi chạy (file .jtl, dùng jmeter-result-report). |
