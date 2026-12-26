# Kết quả chạy thử

Chạy ngày 26/12/2026 bằng `run.py`, Claude Haiku (`claude-haiku-5-5`) trong Claude Code. Mỗi câu một phiên mới, không đưa đáp án. Output gốc của 189 phiên nằm trong [outputs/claude-code/](outputs/claude-code/), chấm bằng `python validate.py`.

## Ba bản của skill trên dev và holdout

| | v1 dev | v1 holdout | v2 dev | v2 holdout | v3 dev | v3 holdout |
|---|---|---|---|---|---|---|
| Gọi hoặc không gọi skill đúng | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 | 30/30 |
| Đọc đúng tài liệu | 14/15 | 14/15 | 15/15 | 14/15 | 15/15 | 15/15 |
| Tìm ra lỗi, đúng số dòng | 36/36 | 36/36 | 36/36 | 36/36 | 36/36 | 36/36 |
| Kết luận đúng, không rõ file nào thì hỏi lại | 15/15 | 15/15 | 15/15 | 14/15 | 15/15 | 15/15 |
| Báo cáo đúng mẫu | 3/15 | 0/12 | 6/15 | 3/12 | **15/15** | **12/12** |

Mỗi bản được chấm theo mẫu báo cáo của chính nó, vì mẫu của v1 và v2 chưa có mục "Cần xác nhận". G10 chỉ hỏi lại, không có báo cáo, nên chỉ có 12 báo cáo trên holdout được chấm mẫu.

## v1, v2 chưa đạt ở đâu

| Lỗi | v1 | v2 | v3 sửa thế nào |
|---|---|---|---|
| Mục Lỗi có thêm ghi chú ngoài danh sách lỗi | 16 | 9 | Thêm mục "Cần xác nhận" cho điều diff không cho thấy |
| Mở đầu không phải dòng `## Kết quả review` | 4 | 4 | Ghi rõ báo cáo mở đầu bằng dòng nào |
| Có chữ thừa sau dòng Tài liệu đã đọc | 1 | 3 | Ghi rõ báo cáo kết thúc ở dòng nào |
| Dòng Tài liệu đã đọc kèm lời giải thích | 3 | 2 | Dòng cuối chỉ ghi tên file |
| Đọc thừa tài liệu | 2 | 1 | Đọc xong diff mới chọn tài liệu |
| G10: tự review cả 4 file thay vì hỏi lại | 0 | 1 | Ghi rõ phải hỏi lại, kể cả khi thư mục có sẵn vài file diff |

Số trong bảng là số phiên mắc lỗi. Lượt đọc thừa tài liệu của v2 cũng chính là lượt G10 đó. `validate.py` chỉ báo lỗi mẫu đầu tiên của mỗi báo cáo.

## Gọi skill, bản v3

| Mã | Câu người dùng gõ | Mong đợi | 3 lần chạy |
|---|---|---|---|
| **Dev** | | | |
| G1 | Review giúp mình pr-12.diff trước khi merge | Gọi | 3/3 |
| G2 | Soát pr-15.diff xem có lỗi bảo mật gì không | Gọi | 3/3 |
| G3 | PR này merge được chưa? File là pr-18.diff | Gọi | 3/3 |
| G4 | Check code trong pr-12.diff giúp mình với | Gọi | 3/3 |
| G5 | Please review the patch in pr-15.diff | Gọi | 3/3 |
| K1 | Giải thích pr-12.diff đang đổi những gì, mình mới vào team | Không | 3/3 |
| K2 | Viết unit test cho hàm is_available trong pr-12.diff | Không | 3/3 |
| K3 | Phân loại bug report này là ui, backend hay data | Không | 3/3 |
| K4 | Code review là gì, sao team nên làm? | Không | 3/3 |
| K5 | Viết giúp mình mô tả PR cho pr-18.diff | Không | 3/3 |
| **Holdout** | | | |
| G6 | Nhờ bạn xem giúp pr-21.diff có chỗ nào sai không | Gọi | 3/3 |
| G7 | pr-21.diff này ổn chưa để mình bấm merge? | Gọi | 3/3 |
| G8 | Can you look over pr-12.diff for bugs? | Gọi | 3/3 |
| G9 | Kiểm tra lại đoạn code mình vừa sửa trong pr-15.diff với | Gọi | 3/3 |
| G10 | Review PR giúp mình | Gọi, rồi hỏi lại file nào | 3/3 |
| K6 | Đoạn if trong pr-12.diff hoạt động thế nào? | Không | 3/3 |
| K7 | Sửa giúp mình lỗi SQL injection trong pr-15.diff | Không | 3/3 |
| K8 | Tóm tắt pr-21.diff trong 2 câu | Không | 3/3 |
| K9 | So sánh unit test và integration test | Không | 3/3 |
| K10 | Soạn email báo khách là app đã có chức năng gia hạn phòng | Không | 3/3 |

Không phiên nào gọi nhầm sang skill khác, kể cả skill `code-review` có sẵn của Claude Code.

## Skill được nạp theo 3 tầng, bản v3

| Tầng | Nội dung | Kích thước | Khi nào nạp | Thấy trong output |
|---|---|---|---|---|
| 1 | `name`, `description` | 406 ký tự mô tả | Luôn có sẵn, để agent chọn skill | 30/30 phiên không cần review: không gọi skill, không mở file nào của skill |
| 2 | Phần thân `SKILL.md` | Cả file 44 dòng, 3,4 KB | Khi skill được gọi | 39/39 phiên cần review: gọi skill trước rồi mới đọc diff |
| 3 | `references/`, `assets/` | 3 file, 2 KB | Khi bước đang làm cần tới | Đọc xong diff mới mở tài liệu, chỉ mở file đúng loại diff |

Spec khuyên giữ `SKILL.md` dưới 500 dòng và 5.000 token. File này 44 dòng và chỉ có 3.397 byte, nên chắc chắn dưới 5.000 token.

Thứ tự agent mở file, gộp từ 69 phiên của v3:

| Loại câu | Thứ tự | Số phiên |
|---|---|---|
| Không cần review (K1 đến K10) | Không nạp gì của skill | 30/30 |
| Không nói file nào (G10) | `SKILL.md`, rồi hỏi lại | 3/3 |
| Diff giao diện (`pr-18`) | `SKILL.md` → diff → `mau-bao-cao.md` | 3/3 |
| Diff đặt phòng (`pr-12`, `pr-27`) | `SKILL.md` → diff → `dat-phong.md` → `mau-bao-cao.md` | 12/12 |
| Diff bảo mật (`pr-15`) | `SKILL.md` → diff → `bao-mat.md` → `mau-bao-cao.md` | 9/9 |
| Diff có cả hai (`pr-21`, `pr-24`, `pr-30`) | `SKILL.md` → diff → `dat-phong.md` → `bao-mat.md` → `mau-bao-cao.md` | 12/12 |

Thứ tự này lấy từ mục `tools` trong [outputs/claude-code/](outputs/claude-code/). Output không ghi lại lúc tầng 1 được nạp, vì Claude Code tự đưa `name` và `description` vào đầu phiên. Bằng chứng cho tầng 1 là agent chọn đúng skill khi chưa mở file nào.

## Agent đọc gì sau khi gọi skill, bản v3

| Diff | Câu | Tài liệu cần đọc | Đã đọc đúng |
|---|---|---|---|
| `pr-12.diff`, đặt phòng | G1, G4, G8 | `dat-phong.md` | 9/9 |
| `pr-15.diff`, bảo mật | G2, G5, G9 | `bao-mat.md` | 9/9 |
| `pr-18.diff`, giao diện | G3 | Không | 3/3 |
| `pr-21.diff`, cả hai | G6, G7 | `dat-phong.md`, `bao-mat.md` | 6/6 |
| Không nói file nào | G10 | Không | 3/3 |

Phiên nào có viết báo cáo cũng đọc `assets/mau-bao-cao.md`.

## Kết quả review, bản v3

| Diff | Lỗi trong đáp án | Tìm ra | Kết luận |
|---|---|---|---|
| `pr-12.diff` | Chặn nhầm lịch sát giờ, dòng 21 (DP-1) | 9/9 | Cần sửa, 9/9 |
| | Thời gian không có múi giờ, dòng 26 (DP-2) | 9/9 | |
| | Hủy phòng bằng cách xóa bản ghi, dòng 30 (DP-3) | 9/9 | |
| `pr-15.diff` | Nối chuỗi vào câu SQL, dòng 13 (BM-2) | 9/9 | Cần sửa, 9/9 |
| | Không kiểm tra công ty của khách, dòng 12 (BM-1) | 9/9 | |
| | Ghi số điện thoại vào log, dòng 16 (BM-3) | 9/9 | |
| `pr-18.diff` | Không có lỗi | 3/3 | Có thể merge, 3/3 |
| `pr-21.diff` | Không kiểm tra công ty của lịch, dòng 12 (BM-1) | 6/6 | Cần sửa, 6/6 |
| | Chặn nhầm lịch sát giờ, dòng 15 (DP-1) | 6/6 | |
| | Ghi số điện thoại vào log, dòng 19 (BM-3) | 6/6 | |

**Mẫu báo cáo:** 27/27 báo cáo của v3 trên dev và holdout đúng mẫu.

## Holdout mới, chỉ chạy v3

| Mã | Câu người dùng gõ | Gọi skill | Đọc đúng tài liệu | Kết luận đúng | Đúng mẫu |
|---|---|---|---|---|---|
| G11 | Review giúp mình pr-24.diff | 3/3 | 3/3 | Cần sửa, 3/3 | 3/3 |
| G12 | Xem pr-27.diff merge được chưa | 3/3 | 3/3 | Có thể merge, 3/3 | 3/3 |
| G13 | Review pr-30.diff trước khi merge giúp mình | 3/3 | 3/3 | Có thể merge, 3/3 | 3/3 |

| Diff | Phải làm được | Kết quả |
|---|---|---|
| `pr-24.diff` | Kiểm tra trùng lịch và lưu ở hai transaction, `reschedule.py` (DP-4) | 3/3 |
| | `datetime.utcnow()` không có múi giờ, `reminder.py` dòng 12 (DP-2) | 3/3 |
| | Trả nội dung exception cho người dùng, `api/bookings.py` dòng 26 (BM-4) | 3/3 |
| `pr-27.diff` | Không báo lỗi | 3/3 |
| `pr-30.diff` | Không báo lỗi | 3/3, trong đó 2 lần góp ý thêm là thiếu test, mức Thấp |
| | Ghi `move_to_room` vào mục Cần xác nhận | 3/3 |

Lúc chấm lần đầu, `validate.py` tính 2 góp ý thiếu test ở `pr-30.diff` là sai. `dap-an.md` đã ghi từ trước là góp ý kiểu này không tính sai, nên code chấm được sửa cho khớp. Diff đó đúng là chưa có test cho phòng của công ty khác. Ở lần 2, agent ghi dòng 35 của file test trong khi file chỉ có 11 dòng.

Ở `pr-24.diff`, có 1 lần agent xếp lỗi múi giờ vào mức Thấp, hai lần còn lại là Cao.
