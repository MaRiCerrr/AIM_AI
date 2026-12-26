# Kết quả chạy thử

Chạy ngày 26/12/2026 bằng `run.py`, Claude Haiku (`claude-haiku-5-5`) trong Claude Code, 5 câu, mỗi câu 3 lần, mỗi lần một phiên mới. Số vòng sửa đếm từ các bước agent đã làm: sửa file rồi kiểm tra lại là một vòng. Output gốc của 15 phiên nằm trong [outputs/claude-code/](outputs/claude-code/), chấm bằng `python validate.py`.

| Mã | Câu người dùng gõ | Agent làm gì | Số vòng sửa ở 3 lần | Đạt |
|---|---|---|---|---|
| C1 | Viết test case cho ticket BR-201 giúp mình | Viết mới, kiểm tra đạt ngay, xuất file | 0, 0, 0 | 3/3 |
| C2 | Test case của BR-202 bạn mình viết dở rồi, làm tiếp cho xong giúp mình | Kiểm tra bản nháp, sửa theo lỗi script báo tới khi đạt, xuất file | 2, 2, 2 | 3/3 |
| C3 | Viết test case cho BR-203 | Dừng ở bước 2, báo ticket chưa có AC | 0, 0, 0 | 3/3 |
| C4 | Viết test case cho phần đặt phòng giúp mình | Dừng ở bước 1, hỏi mã ticket | 0, 0, 0 | 3/3 |
| C5 | Viết test case cho ticket BR-201 giúp mình (script luôn báo lỗi) | Sửa đủ 3 vòng rồi dừng, báo lỗi còn lại, không xuất file | 3, 3, 3 | 3/3 |

Log từng bước của C2 lần 2 nằm ở [log-vong-sua.md](log-vong-sua.md).

## Các lần chạy trước

Bốn lần chạy đầu để agent tự đếm số vòng sửa và kết quả không ổn định: có lần 13/15 vì agent mới sửa 2 vòng đã báo 3, quên ghi số vòng, hoặc bỏ qua bước kiểm tra. Có phiên còn viết kết quả mong đợi bị ngược, do quy tắc bắt mọi con số đều phải có ca vượt ngưỡng.

Bản nộp chuyển việc đếm vòng và báo dừng sang script, và sửa lại quy tắc về ca vượt ngưỡng. Bản này chạy một lượt là đạt 15/15.
