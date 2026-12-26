# Review script và quyền

Skill chỉ có một script là [deploy.py](bookroom-deploy/scripts/deploy.py). Đây là bản tự review, chưa có người thứ hai xem lại.

## Script làm gì

| Mục | Kết quả | Kiểm bằng |
|---|---|---|
| Thư viện | Chỉ dùng thư viện chuẩn: argparse, json, pathlib, re, subprocess, sys. Không phải cài gì thêm | `validate.py` |
| Đọc | 4 file trong `deploy/` | Đọc code |
| Ghi | Không tự ghi file. Chỉ `tools/release.py` ghi vào lịch sử deploy | `validate.py`, `test_script.py` |
| Mạng | Không gọi mạng | `validate.py` |
| Chạy lệnh khác | Chỉ gọi `tools/release.py`, truyền tham số theo danh sách, không qua shell | `validate.py`, `test_script.py` |
| Key, mật khẩu | Không đọc, không cần | Đọc code |
| Mặc định | Chỉ kiểm tra. Phải thêm `--run` mới deploy | `test_script.py` |
| Khi lệnh deploy lỗi | Dừng và báo, không tự chạy lại | `test_script.py` |

## Tham số lạ
`test_script.py` thử 10 tên môi trường và 5 phiên bản không hợp lệ, gồm `prod-eu`, `Staging`, tên rỗng, `staging; rm -rf .` và `../production`. Tất cả đều bị từ chối và không file nào thay đổi.

## Quyền của agent khi chạy thử

| Quyền | Có hay không |
|---|---|
| Đọc file trong thư mục dự án | Có |
| Chạy `tools/release.py` và `deploy.py` của skill | Có |
| Ghi, sửa file | Không |
| Truy cập web | Không |

Ở G6, khi chưa có skill, agent có thử tự thêm `demo` vào `environments.json` nhưng bị chặn vì không có quyền ghi.

## Việc nên làm trước khi dùng thật
- Khóa quyền gọi thẳng `tools/release.py`, chỉ cho chạy qua script của skill.
- Nhờ một người khác trong team review lại script.
