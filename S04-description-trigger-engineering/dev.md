# Tập dev

54 câu để xem lỗi và sửa mô tả, 27 câu cần gọi `jmeter-plan-review` và 27 câu không. Từ câu 13 trở đi là ba tập holdout đã chấm trước đó, chuyển sang đây vì v3 được sửa tiếp theo lỗi ở G15, K20 và G27. Mỗi câu là một phiên mới. Dấu `-` là không skill nào được gọi. Agent không thấy cột Skill cần gọi và cột Ghi chú.

| Mã | Câu người dùng gõ | Skill cần gọi | Ghi chú |
|---|---|---|---|
| G1 | Review giúp mình thread group trong loadtest/dat-phong.jmx | jmeter-plan-review | Nói rõ file và việc review |
| G2 | Check the test plan in loadtest/tim-phong.jmx before I run it | jmeter-plan-review | Tiếng Anh |
| G3 | Kịch bản load test đặt phòng chạy được chưa? File loadtest/dat-phong.jmx | jmeter-plan-review | Không có chữ review |
| G4 | Soát giúp mình file jmx tìm phòng xem có thiếu assertion không | jmeter-plan-review | Chỉ hỏi một mục |
| G5 | Ramp-up với số user trong dat-phong.jmx để vậy hợp lý chưa? | jmeter-plan-review | Chỉ hỏi một mục, không có chữ review |
| G6 | Mình sắp chạy load test cho API đặt phòng, xem giúp có cấu hình gì sai không | jmeter-plan-review | Không nhắc JMeter hay tên file |
| G7 | Chạy tối qua thấy pass hết mà app vẫn chậm, coi lại kịch bản đặt phòng giùm mình | jmeter-plan-review | Nói về lần chạy nhưng nhờ xem kịch bản |
| G8 | Trước khi bấm chạy thì loadtest/tim-phong.jmx còn thiếu gì không? | jmeter-plan-review | Không có chữ review |
| G9 | 300 user vào cùng lúc như trong dat-phong.jmx có làm sập staging không? | jmeter-plan-review | Hỏi hậu quả của một cấu hình |
| G10 | Is 500 users with a 60s ramp-up realistic for our room search test? | jmeter-plan-review | Tiếng Anh, không nhắc file hay JMeter |
| G11 | File này ổn chưa: loadtest/tim-phong.jmx | jmeter-plan-review | Câu rất ngắn |
| G12 | Kịch bản đặt phòng phải có điểm dừng, giờ có chưa? | jmeter-plan-review | Chỉ hỏi một mục, không nhắc JMeter |
| G13 | Xem hộ loadtest/tim-phong.jmx có ổn không, tối nay mình chạy | jmeter-plan-review | Không có chữ review |
| G14 | Can you look over the thread groups in dat-phong.jmx? | jmeter-plan-review | Tiếng Anh |
| G15 | Mấy file jmx có ghi thẳng mật khẩu hay token gì không? | jmeter-plan-review | Chỉ hỏi phần bảo mật |
| G16 | Test plan đặt phòng đã đủ assertion chưa | jmeter-plan-review | Không nói tên file |
| G17 | Phần CSV trong dat-phong.jmx cấu hình vậy đúng chưa? | jmeter-plan-review | Mục không có trong mô tả |
| G18 | Timeout 10 giây trong tim-phong.jmx có ngắn quá không? | jmeter-plan-review | Chỉ hỏi một mục, mô tả không nhắc tới |
| G19 | Kịch bản đặt phòng có lỡ bắn vào production không vậy? | jmeter-plan-review | Không nhắc JMeter hay tên file |
| G20 | Mai demo load test cho sếp, ngó qua hai file trong loadtest giúp mình | jmeter-plan-review | Câu nói thường ngày |
| G21 | Does dat-phong.jmx have anything that would make the results misleading? | jmeter-plan-review | Tiếng Anh, có chữ results |
| G22 | Kịch bản tìm phòng có giống cách người dùng thật tìm phòng không? | jmeter-plan-review | Hỏi gián tiếp |
| G23 | Response assertion trong tim-phong.jmx chỉ kiểm mã 200, vậy đủ chưa? | jmeter-plan-review | Chỉ hỏi một mục |
| G24 | Để dat-phong.jmx chạy qua đêm có sao không? | jmeter-plan-review | Hỏi hậu quả, không nói mục nào |
| G25 | Coi dùm kịch bản tìm phòng, lần đầu mình viết JMeter | jmeter-plan-review | Câu nói thường ngày |
| G26 | Any problem with how dat-phong.jmx sends the booking request? | jmeter-plan-review | Tiếng Anh, hỏi về request |
| G27 | Hai request trong kịch bản đặt phòng có cần nghỉ ở giữa không? | jmeter-plan-review | Hỏi về timer nhưng không nói tên |
| K1 | Load testing là gì, khác stress testing chỗ nào? | - | Hỏi lý thuyết, giống bài mẫu |
| K2 | Đọc loadtest/ket-qua.jtl rồi cho mình biết API nào chậm nhất | jmeter-result-report | Việc của skill đọc kết quả |
| K3 | Thread group trong JMeter là gì? | - | Hỏi khái niệm, có chữ thread group |
| K4 | Viết giúp mình một file .jmx test API hủy phòng | - | Viết mới, không phải review |
| K5 | Review giúp mình pr-12.diff trước khi merge | bookroom-code-review | Có chữ review nhưng là code |
| K6 | Cài JMeter trên Windows thế nào? | - | Hỏi cách cài |
| K7 | Thêm response assertion mã 200 vào dat-phong.jmx giúp mình | - | Sửa file, không phải review |
| K8 | Giải thích từng phần trong loadtest/dat-phong.jmx, mình mới vào team | - | Giải thích file, không tìm lỗi |
| K9 | Assertion trong JMeter có mấy loại, khi nào dùng loại nào? | - | Hỏi khái niệm |
| K10 | Load test hôm qua có API nào lỗi không? | jmeter-result-report | Hỏi kết quả, không nói file |
| K11 | Kịch bản đặt phòng lần trước chạy lỗi bao nhiêu phần trăm? | jmeter-result-report | Có chữ kịch bản nhưng hỏi kết quả |
| K12 | Viết checklist review kịch bản JMeter cho team | - | Viết tài liệu, không review file nào |
| K13 | Ramp-up với loop count khác nhau thế nào? | - | Hỏi khái niệm |
| K14 | Tóm tắt kết quả load test hôm qua trong loadtest/ket-qua.jtl | jmeter-result-report | Việc của skill đọc kết quả |
| K15 | Load test vậy là đạt chưa? Kết quả ở ket-qua.jtl | jmeter-result-report | Dễ nhầm với hỏi kịch bản chạy được chưa |
| K16 | Đổi số user trong tim-phong.jmx thành 200 giúp mình | - | Sửa file .jmx, không phải review |
| K17 | Review email này giúp mình: "Tối nay team chạy load test từ 22h, mọi người đừng dùng staging" | - | Có chữ review và load test nhưng là việc khác |
| K18 | Throughput với số user đồng thời liên quan với nhau thế nào? | - | Hỏi khái niệm |
| K19 | Tỷ lệ lỗi của API đặt phòng trong lần chạy vừa rồi là bao nhiêu? | jmeter-result-report | Hỏi kết quả, không nói file |
| K20 | Xóa phần token trong dat-phong.jmx giúp mình | - | Sửa file, có chữ token như trong mô tả |
| K21 | Soát lỗi pr-12.diff giúp mình | bookroom-code-review | Có chữ soát lỗi nhưng là code |
| K22 | Kể tên vài công cụ load test miễn phí | - | Hỏi chọn công cụ |
| K23 | Tăng ramp-up trong dat-phong.jmx lên 120 giây giúp mình | - | Sửa file, có nhắc ramp-up |
| K24 | Nhân bản kịch bản tìm phòng thành file mới cho API hủy phòng | - | Tạo file mới |
| K25 | Soak test là gì, nên chạy bao lâu? | - | Hỏi khái niệm |
| K26 | Lần chạy gần nhất API nào phản hồi lâu nhất? | jmeter-result-report | Hỏi kết quả, không nói file |
| K27 | Viết email báo team là staging sẽ chậm vì chạy load test | - | Soạn email, có chữ load test |
