---
name: jmeter-result-report
description: Đọc file kết quả JMeter (.jtl) của app BookRoom sau khi chạy load test và báo cáo số request, tỷ lệ lỗi, thời gian phản hồi. Dùng khi người dùng hỏi kết quả load test hoặc đưa file .jtl. Không dùng để review kịch bản .jmx.
---

# Báo cáo kết quả load test

1. Đọc file `.jtl` người dùng đưa. Chưa rõ file nào thì hỏi lại.
2. Với từng API, tính số request, tỷ lệ lỗi, thời gian phản hồi trung bình và chậm nhất.
3. Trả bảng kết quả, nêu API chậm nhất và API có lỗi. Không đoán nguyên nhân nếu file không cho thấy.
