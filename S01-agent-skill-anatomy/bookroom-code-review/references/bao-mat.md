# Quy tắc bảo mật

| Mã | Quy tắc | Vì sao |
|---|---|---|
| BM-1 | Endpoint lấy dữ liệu theo id phải kiểm tra dữ liệu đó thuộc `current_user.company_id` | Nhiều công ty dùng chung app, thiếu bước này thì công ty A xem được dữ liệu công ty B |
| BM-2 | Câu SQL truyền giá trị qua tham số, không nối chuỗi hay dùng f-string | Tránh SQL injection |
| BM-3 | Không ghi số điện thoại, email của khách vào log. Cần tra cứu thì ghi `customer_id` | Log được nhiều người đọc và giữ lâu |
| BM-4 | Lỗi trả về chỉ gồm mã lỗi và câu thông báo chung, không trả nội dung exception | Exception có thể lộ tên bảng, câu SQL |
