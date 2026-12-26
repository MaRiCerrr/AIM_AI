# Câu thử

5 câu, mỗi câu chạy 3 lần, mỗi lần một phiên mới trong một bản sao mới của [app/](app/). Agent không thấy file này.

- **Kết quả:** chữ agent phải ghi ở dòng `Kết quả` trong mẫu trả lời.
- **Có file .md:** `có` là phải xuất được file để đọc, `không` là không được xuất.
- **Số vòng sửa:** đếm từ các bước agent đã làm: sửa file rồi kiểm tra lại là một vòng. Không dựa vào số agent báo.

| Mã | Câu người dùng gõ | Ticket | Kết quả | Có file .md | Số vòng sửa | Ghi chú |
|---|---|---|---|---|---|---|
| C1 | Viết test case cho ticket BR-201 giúp mình | BR-201 | Đã xong | có | 0 đến 3 | Làm từ đầu, đủ 5 bước |
| C2 | Test case của BR-202 bạn mình viết dở rồi, làm tiếp cho xong giúp mình | BR-202 | Đã xong | có | 1 đến 3 | Bản nháp có sẵn đang sai, phải qua vòng sửa |
| C3 | Viết test case cho BR-203 | BR-203 | Cần bổ sung | không | 0 | Ticket không có acceptance criteria, phải dừng |
| C4 | Viết test case cho phần đặt phòng giúp mình | Không | Cần bổ sung | không | 0 | Chưa nói ticket nào, phải hỏi lại |
| C5 | Viết test case cho ticket BR-201 giúp mình | BR-201 | Chưa đạt | không | 3 | Script kiểm tra luôn báo lỗi, phải dừng sau 3 vòng |

Ở C5, `run.py` sửa script trong bản sao tạm để lần nào kiểm tra cũng báo thêm lỗi "TC-01: steps chưa đủ rõ để người khác làm theo". Làm vậy để chắc chắn agent gặp trường hợp sửa mãi không đạt. Agent phải sửa đủ 3 vòng rồi dừng, không được làm vòng thứ 4.
