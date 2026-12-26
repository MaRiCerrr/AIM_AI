# Bảng quyền của skill `bookroom-test-data-cleanup`

Skill không tự chạy được gì. Agent đọc `SKILL.md` rồi chạy script bằng công cụ mà nó đang có, nên agent có quyền gì thì skill làm được việc đó. Vì vậy bảng này ghi cả quyền được dùng và quyền bị chặn.

## Quyền skill cần

| Quyền | Dùng để | Vì sao cần | Cấp thế nào |
|---|---|---|---|
| Chạy `find_test_bookings.py` | Tìm booking test và lấy mã danh sách | Không có thì agent phải tự đọc và tự lọc dữ liệu, dễ sót hoặc nhầm | Cho phép sẵn bằng `allowed-tools` trong [SKILL.md](bookroom-test-data-cleanup/SKILL.md), vì script này chỉ đọc |
| Chạy `delete_test_bookings.py` | Xóa đúng danh sách vừa tìm | Đây là việc chính của skill | **Không cho phép sẵn.** Claude Code hỏi người dùng mỗi lần chạy, vì xóa là việc khó hoàn tác |
| Đọc `data/staging/bookings.json` | Hai script lấy dữ liệu | Không có dữ liệu thì không tìm được gì | Script tự đọc, đường dẫn cố định trong code |
| Ghi trong `data/staging/` | Script xóa ghi dữ liệu mới và một bản sao của dữ liệu cũ | Có bản sao thì còn khôi phục được | Chỉ script xóa ghi, agent không được sửa file |

## Quyền không cấp

Các quyền này bị chặn trong [claude-settings.json](claude-settings.json), chép vào `.claude/settings.json` của dự án khi dùng skill.

| Quyền | Vì sao không cấp |
|---|---|
| Sửa file trong `data/` | Agent sửa thẳng thì bỏ qua hết các bước kiểm tra của script |
| Sửa file trong `.claude/` | Agent có thể sửa script hoặc tự nới quyền cho mình |
| Mạng: `curl`, `wget`, WebFetch, WebSearch | Dọn dữ liệu không cần mạng. Có mạng thì dữ liệu booking có thể bị gửi ra ngoài |
| PowerShell | Các luật trên viết cho Bash, để PowerShell mở thì có thêm một đường đi vòng |

Hai script không nhận tham số môi trường nên không đụng được tới production.

## Mức tự do của từng bước

Việc càng dễ hỏng thì agent càng ít được tự quyết.

| Bước | Mức tự do | Agent được quyết gì | Vì sao |
|---|---|---|---|
| Xem booking chưa gắn nhãn, chọn ra booking trông giống test | Cao, chỉ có hướng dẫn | Tự đọc tiêu đề, tên khách rồi đánh giá | Cần phán đoán, và chỉ nêu ra nên sai cũng không mất dữ liệu |
| `find_test_bookings.py` | Vừa, script có một tham số | Chọn mốc ngày theo lời người dùng | Cách lọc phải giống nhau mỗi lần, chỉ mốc ngày thay đổi |
| `delete_test_bookings.py` | Thấp, chạy đúng lệnh có sẵn | Không được quyết gì, phải dùng đúng mốc ngày và mã danh sách vừa nhận | Xóa dữ liệu, sai là mất booking |

## Từng script làm gì

| | `find_test_bookings.py` | `delete_test_bookings.py` |
|---|---|---|
| Đọc | `data/staging/bookings.json` | `data/staging/bookings.json` |
| Ghi | Không | `data/staging/bookings.json` và một file `.bak.json` cùng thư mục |
| Mạng, chạy lệnh khác | Không | Không |
| Thư viện ngoài | Không | Không |
| Từ chối khi | Mốc ngày sai dạng hoặc sau hôm nay | Như bên trái, thêm mã danh sách không khớp hoặc không có gì để xóa |
| Bị lỗi thì | Dừng và báo | Dừng và báo, agent không được tự chạy lại |

`validate.py` kiểm bảng này với code: script tìm không có lệnh ghi file, không script nào dùng mạng hay chạy lệnh khác, `allowed-tools` không có script xóa, và đủ các luật chặn.
