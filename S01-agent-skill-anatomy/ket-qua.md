# Kết quả chạy thử

Chạy ngày 26/12/2026 bằng Claude Haiku (`claude-haiku-5-5`) trong Claude Code. Mỗi câu một phiên mới, không đưa đáp án. Output gốc của 120 phiên nằm trong [output.json](output.json).

## Ba bản của skill

| | v1 | v2 | v3 (bản nộp) | v3 |
|---|---|---|---|---|
| Tập, mỗi câu 3 lần | Dev | Dev | Dev | Holdout |
| Gọi skill khi cần review | 15/15 | 15/15 | 15/15 | 15/15 |
| Không gọi khi không cần | 15/15 | 15/15 | 15/15 | 15/15 |
| Tài liệu được đọc khớp đáp án | 15/15 | 15/15 | 15/15 | 15/15 |
| Tìm đủ lỗi, đúng số dòng | 36/36 | 36/36 | 36/36 | 36/36 |
| Không báo lỗi ở diff sạch | 3/3 | 3/3 | 3/3 | Không có diff sạch |
| Báo cáo đúng mẫu | 1/15 | 2/15 | **15/15** | **12/12** |

Mỗi bản được chấm theo mẫu báo cáo của chính nó, vì mẫu của v1 và v2 chưa có mục "Cần xác nhận". G10 chỉ hỏi lại, không có báo cáo, nên holdout có 12 báo cáo.

## Báo cáo v1, v2 lệch mẫu ở đâu

| Lỗi | v3 sửa thế nào |
|---|---|
| Thêm ghi chú trong mục Lỗi hoặc ở cuối báo cáo, thường là điều chưa chắc | Thêm mục "Cần xác nhận" cho điều diff không cho thấy |
| Mất dòng tiêu đề, hoặc dòng Tài liệu đã đọc kèm lời giải thích | Ghi rõ báo cáo mở đầu và kết thúc ở dòng nào, dòng cuối chỉ ghi tên file |
| v2 có 2 lần không đưa "thiếu test" vào mục Lỗi | Ghi rõ đổi logic mà không có test là lỗi mức Thấp |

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

**Mẫu báo cáo:** 27/27 báo cáo của v3 đúng mẫu.
