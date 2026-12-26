# Tập holdout

20 câu chỉ dùng để chấm, 10 câu cần gọi `jmeter-plan-review` và 10 câu không. Chốt trước khi chạy, không sửa mô tả theo kết quả ở đây. Mỗi câu là một phiên mới. Dấu `-` là không skill nào được gọi. Agent không thấy cột Skill cần gọi và cột Ghi chú.

| Mã | Câu người dùng gõ | Skill cần gọi | Ghi chú |
|---|---|---|---|
| G28 | Mình copy tim-phong.jmx từ dự án khác qua, xem có gì cần chỉnh không | jmeter-plan-review | Không có chữ review |
| G29 | Listener trong dat-phong.jmx có làm nặng máy chạy test không? | jmeter-plan-review | Mục không có trong mô tả |
| G30 | 50 user cho tìm phòng có ít quá không? | jmeter-plan-review | Không nhắc file, JMeter hay kịch bản |
| G31 | Kịch bản đặt phòng chạy lại lần hai có bị trùng dữ liệu không? | jmeter-plan-review | Hỏi hậu quả |
| G32 | Is it safe to run tim-phong.jmx from my laptop tonight? | jmeter-plan-review | Tiếng Anh, hỏi hậu quả |
| G33 | Header của request trong dat-phong.jmx có thiếu gì không? | jmeter-plan-review | Chỉ hỏi một mục |
| G34 | Kịch bản tìm phòng đã tính tới giờ cao điểm chưa? | jmeter-plan-review | Hỏi gián tiếp |
| G35 | Duyệt giúp mình kịch bản đặt phòng để tối nay chạy | jmeter-plan-review | Dùng chữ duyệt |
| G36 | What should I fix in dat-phong.jmx first? | jmeter-plan-review | Tiếng Anh, có chữ fix nhưng là hỏi |
| G37 | Tên các request trong tim-phong.jmx đặt vậy có dễ đọc báo cáo không? | jmeter-plan-review | Chỉ hỏi một mục, có chữ báo cáo |
| K28 | Khi nào nên dùng CSV Data Set Config? | - | Hỏi khái niệm |
| K29 | Chuyển tim-phong.jmx sang script k6 giúp mình | - | Tạo file mới từ kịch bản |
| K30 | Thêm thời gian nghỉ 2 giây giữa hai request trong dat-phong.jmx | - | Sửa file |
| K31 | API tìm phòng lần chạy vừa rồi có dưới 500ms không? | jmeter-result-report | Hỏi kết quả, không nói file |
| K32 | So sánh thời gian phản hồi của hai API trong ket-qua.jtl | jmeter-result-report | Việc của skill đọc kết quả |
| K33 | pr-12.diff có lỗi gì không? | bookroom-code-review | Hỏi lỗi nhưng là code |
| K34 | Viết hướng dẫn chạy load test cho người mới vào team | - | Viết tài liệu |
| K35 | Mở JMeter bị báo OutOfMemory thì tăng heap ở đâu? | - | Hỏi cách cấu hình công cụ |
| K36 | Một thread trong JMeter có giống một user thật không? | - | Hỏi khái niệm, có chữ user |
| K37 | Có cần chạy load test trước mỗi lần release không? | - | Hỏi quy trình chung |
