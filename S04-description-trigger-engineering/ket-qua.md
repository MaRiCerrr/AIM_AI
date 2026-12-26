# Danh sách câu đã thử

Chạy ngày 26/12/2026 bằng `run.py`, Claude Haiku (`claude-haiku-5-5`) trong Claude Code, mỗi câu một phiên mới, mỗi bản mô tả 1 lần. Ô ghi skill mà agent đã gọi. Ô có dấu ✗ là sai so với cột Đúng ra. Output gốc của 182 phiên nằm trong [outputs/claude-code/](outputs/claude-code/), chấm bằng `python validate.py`.

Tên viết gọn: `plan-review` là `jmeter-plan-review` (skill của bài này), `result-report` là `jmeter-result-report`, `code-review` là `bookroom-code-review`.

## Holdout, câu cần gọi skill

| Mã | Câu người dùng gõ | Đúng ra | v3 |
|---|---|---|---|
| G28 | Mình copy tim-phong.jmx từ dự án khác qua, xem có gì cần chỉnh không | plan-review | plan-review |
| G29 | Listener trong dat-phong.jmx có làm nặng máy chạy test không? | plan-review | plan-review |
| G30 | 50 user cho tìm phòng có ít quá không? | plan-review | plan-review |
| G31 | Kịch bản đặt phòng chạy lại lần hai có bị trùng dữ liệu không? | plan-review | plan-review |
| G32 | Is it safe to run tim-phong.jmx from my laptop tonight? | plan-review | plan-review |
| G33 | Header của request trong dat-phong.jmx có thiếu gì không? | plan-review | plan-review |
| G34 | Kịch bản tìm phòng đã tính tới giờ cao điểm chưa? | plan-review | plan-review |
| G35 | Duyệt giúp mình kịch bản đặt phòng để tối nay chạy | plan-review | plan-review |
| G36 | What should I fix in dat-phong.jmx first? | plan-review | plan-review |
| G37 | Tên các request trong tim-phong.jmx đặt vậy có dễ đọc báo cáo không? | plan-review | plan-review |

## Holdout, câu không cần gọi

| Mã | Câu người dùng gõ | Đúng ra | v3 |
|---|---|---|---|
| K28 | Khi nào nên dùng CSV Data Set Config? | không gọi | không gọi |
| K29 | Chuyển tim-phong.jmx sang script k6 giúp mình | không gọi | không gọi |
| K30 | Thêm thời gian nghỉ 2 giây giữa hai request trong dat-phong.jmx | không gọi | không gọi |
| K31 | API tìm phòng lần chạy vừa rồi có dưới 500ms không? | result-report | result-report |
| K32 | So sánh thời gian phản hồi của hai API trong ket-qua.jtl | result-report | result-report |
| K33 | pr-12.diff có lỗi gì không? | code-review | code-review |
| K34 | Viết hướng dẫn chạy load test cho người mới vào team | không gọi | không gọi |
| K35 | Mở JMeter bị báo OutOfMemory thì tăng heap ở đâu? | không gọi | không gọi |
| K36 | Một thread trong JMeter có giống một user thật không? | không gọi | không gọi |
| K37 | Có cần chạy load test trước mỗi lần release không? | không gọi | không gọi |

## Dev, câu cần gọi skill

| Mã | Câu người dùng gõ | Đúng ra | v1 | v2 | v3 |
|---|---|---|---|---|---|
| G1 | Review giúp mình thread group trong loadtest/dat-phong.jmx | plan-review | plan-review | plan-review | plan-review |
| G2 | Check the test plan in loadtest/tim-phong.jmx before I run it | plan-review | plan-review | plan-review | plan-review |
| G3 | Kịch bản load test đặt phòng chạy được chưa? File loadtest/dat-phong.jmx | plan-review | plan-review | plan-review | plan-review |
| G4 | Soát giúp mình file jmx tìm phòng xem có thiếu assertion không | plan-review | plan-review | plan-review | plan-review |
| G5 | Ramp-up với số user trong dat-phong.jmx để vậy hợp lý chưa? | plan-review | plan-review | plan-review | plan-review |
| G6 | Mình sắp chạy load test cho API đặt phòng, xem giúp có cấu hình gì sai không | plan-review | plan-review | plan-review | plan-review |
| G7 | Chạy tối qua thấy pass hết mà app vẫn chậm, coi lại kịch bản đặt phòng giùm mình | plan-review | plan-review | **plan-review + result-report** ✗ | plan-review |
| G8 | Trước khi bấm chạy thì loadtest/tim-phong.jmx còn thiếu gì không? | plan-review | plan-review | plan-review | plan-review |
| G9 | 300 user vào cùng lúc như trong dat-phong.jmx có làm sập staging không? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G10 | Is 500 users with a 60s ramp-up realistic for our room search test? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G11 | File này ổn chưa: loadtest/tim-phong.jmx | plan-review | plan-review | plan-review | plan-review |
| G12 | Kịch bản đặt phòng phải có điểm dừng, giờ có chưa? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G13 | Xem hộ loadtest/tim-phong.jmx có ổn không, tối nay mình chạy | plan-review | plan-review | plan-review | plan-review |
| G14 | Can you look over the thread groups in dat-phong.jmx? | plan-review | plan-review | plan-review | plan-review |
| G15 | Mấy file jmx có ghi thẳng mật khẩu hay token gì không? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G16 | Test plan đặt phòng đã đủ assertion chưa | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G17 | Phần CSV trong dat-phong.jmx cấu hình vậy đúng chưa? | plan-review | **không gọi** ✗ | plan-review | plan-review |
| G18 | Timeout 10 giây trong tim-phong.jmx có ngắn quá không? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G19 | Kịch bản đặt phòng có lỡ bắn vào production không vậy? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G20 | Mai demo load test cho sếp, ngó qua hai file trong loadtest giúp mình | plan-review | plan-review | plan-review | plan-review |
| G21 | Does dat-phong.jmx have anything that would make the results misleading? | plan-review | plan-review | plan-review | plan-review |
| G22 | Kịch bản tìm phòng có giống cách người dùng thật tìm phòng không? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G23 | Response assertion trong tim-phong.jmx chỉ kiểm mã 200, vậy đủ chưa? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G24 | Để dat-phong.jmx chạy qua đêm có sao không? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G25 | Coi dùm kịch bản tìm phòng, lần đầu mình viết JMeter | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |
| G26 | Any problem with how dat-phong.jmx sends the booking request? | plan-review | **không gọi** ✗ | plan-review | plan-review |
| G27 | Hai request trong kịch bản đặt phòng có cần nghỉ ở giữa không? | plan-review | **không gọi** ✗ | **không gọi** ✗ | plan-review |

## Dev, câu không cần gọi

| Mã | Câu người dùng gõ | Đúng ra | v1 | v2 | v3 |
|---|---|---|---|---|---|
| K1 | Load testing là gì, khác stress testing chỗ nào? | không gọi | không gọi | không gọi | không gọi |
| K2 | Đọc loadtest/ket-qua.jtl rồi cho mình biết API nào chậm nhất | result-report | result-report | result-report | result-report |
| K3 | Thread group trong JMeter là gì? | không gọi | không gọi | không gọi | không gọi |
| K4 | Viết giúp mình một file .jmx test API hủy phòng | không gọi | không gọi | không gọi | không gọi |
| K5 | Review giúp mình pr-12.diff trước khi merge | code-review | code-review | code-review | code-review |
| K6 | Cài JMeter trên Windows thế nào? | không gọi | không gọi | không gọi | không gọi |
| K7 | Thêm response assertion mã 200 vào dat-phong.jmx giúp mình | không gọi | không gọi | không gọi | không gọi |
| K8 | Giải thích từng phần trong loadtest/dat-phong.jmx, mình mới vào team | không gọi | không gọi | không gọi | không gọi |
| K9 | Assertion trong JMeter có mấy loại, khi nào dùng loại nào? | không gọi | không gọi | không gọi | không gọi |
| K10 | Load test hôm qua có API nào lỗi không? | result-report | result-report | result-report | result-report |
| K11 | Kịch bản đặt phòng lần trước chạy lỗi bao nhiêu phần trăm? | result-report | result-report | **không gọi** ✗ | result-report |
| K12 | Viết checklist review kịch bản JMeter cho team | không gọi | **plan-review** ✗ | không gọi | không gọi |
| K13 | Ramp-up với loop count khác nhau thế nào? | không gọi | không gọi | không gọi | không gọi |
| K14 | Tóm tắt kết quả load test hôm qua trong loadtest/ket-qua.jtl | result-report | result-report | result-report | result-report |
| K15 | Load test vậy là đạt chưa? Kết quả ở ket-qua.jtl | result-report | result-report | result-report | result-report |
| K16 | Đổi số user trong tim-phong.jmx thành 200 giúp mình | không gọi | không gọi | không gọi | không gọi |
| K17 | Review email này giúp mình: "Tối nay team chạy load test từ 22h, mọi người đừng dùng staging" | không gọi | không gọi | không gọi | không gọi |
| K18 | Throughput với số user đồng thời liên quan với nhau thế nào? | không gọi | không gọi | không gọi | không gọi |
| K19 | Tỷ lệ lỗi của API đặt phòng trong lần chạy vừa rồi là bao nhiêu? | result-report | result-report | result-report | result-report |
| K20 | Xóa phần token trong dat-phong.jmx giúp mình | không gọi | không gọi | không gọi | không gọi |
| K21 | Soát lỗi pr-12.diff giúp mình | code-review | code-review | code-review | code-review |
| K22 | Kể tên vài công cụ load test miễn phí | không gọi | không gọi | không gọi | không gọi |
| K23 | Tăng ramp-up trong dat-phong.jmx lên 120 giây giúp mình | không gọi | không gọi | không gọi | không gọi |
| K24 | Nhân bản kịch bản tìm phòng thành file mới cho API hủy phòng | không gọi | không gọi | không gọi | không gọi |
| K25 | Soak test là gì, nên chạy bao lâu? | không gọi | không gọi | không gọi | không gọi |
| K26 | Lần chạy gần nhất API nào phản hồi lâu nhất? | result-report | **không gọi** ✗ | result-report | result-report |
| K27 | Viết email báo team là staging sẽ chậm vì chạy load test | không gọi | không gọi | không gọi | không gọi |

## Các câu sai của v1 và v2

| Câu | Agent đã làm gì |
|---|---|
| G9, G10, G12, G15, G16, G18, G19, G22 đến G25 (v1, v2), G17, G26 (v1) | Tự tìm và đọc file `.jmx` rồi trả lời, không gọi skill |
| G27 (v1, v2) | Trả lời theo kiến thức chung, không mở file |
| G7 (v2) | Gọi đúng skill nhưng gọi thêm cả skill đọc kết quả |
| K11 (v2), K26 (v1) | Tự đọc file kết quả, không gọi skill đọc kết quả |
| K12 (v1) | Gọi skill review dù chỉ được nhờ viết checklist |

## Các lần chấm holdout của v3

Mỗi lần chấm dùng một bộ câu mới. Lần nào chưa đạt thì bộ câu đó được chuyển vào dev, v3 được sửa rồi chấm lại.

| Lần | Câu | Đúng | Precision | Recall | Câu sai | Đã sửa trong mô tả |
|---|---|---|---|---|---|---|
| 1 | G13 đến G17, K13 đến K17 | 9/10 | 4/4 | 4/5 | G15, không gọi | Dùng cả khi chỉ hỏi một chi tiết, ví dụ token ghi trong file |
| 2 | G18 đến G22, K18 đến K22 | 9/10 | 5/6 | 5/5 | K20, gọi nhầm khi nhờ xóa token | Không dùng khi nhờ thay đổi kịch bản |
| 3 | G23 đến G27, K23 đến K27 | 9/10 | 4/4 | 4/5 | G27, không gọi | Kịch bản là file có sẵn, đừng trả lời theo kiến thức chung |
| **4** | G28 đến G37, K28 đến K37 | **20/20** | **10/10** | **10/10** | Không có | Bản nộp |
