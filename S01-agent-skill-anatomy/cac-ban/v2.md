---
name: bookroom-code-review
description: Review code theo quy tắc riêng của team BookRoom và trả báo cáo theo mẫu của team. Dùng cho mọi yêu cầu review, soát lỗi, check code hoặc hỏi có merge được không (review, check a patch) trên file .diff, .patch hay pull request trong dự án này, kể cả khi người dùng không nhắc tên BookRoom hoặc chỉ hỏi về bảo mật. Không dùng để giải thích code, viết code, viết test, viết mô tả PR hay phân loại bug report.
---

# Review code BookRoom

Đọc diff, đối chiếu với quy tắc của team và trả báo cáo. Chỉ review, không sửa code.

## Các bước

1. **Lấy diff.** Đọc file diff người dùng đưa. Nếu không có diff nào thì hỏi người dùng rồi dừng, không đoán nội dung.
2. **Chọn tài liệu cần đọc** theo phần code bị đổi:

   | Diff đụng tới | Đọc |
   |---|---|
   | Đặt phòng, trùng lịch, thời gian, hủy phòng | [references/dat-phong.md](references/dat-phong.md) |
   | API endpoint, câu SQL, log, thông tin khách | [references/bao-mat.md](references/bao-mat.md) |
   | Chỉ giao diện, chữ hiển thị, tài liệu | Không cần đọc file nào |

   Diff đụng tới cả hai nhóm thì đọc cả hai. Không mở file của nhóm mà diff không đụng tới.
3. **Tìm lỗi trong các dòng được thêm hoặc sửa.** Xem code có chạy đúng mục đích không, có vi phạm quy tắc vừa đọc không, và logic mới có test chưa.
4. **Lọc lại.** Chỉ giữ lỗi chỉ ra được dòng code và hậu quả cụ thể. Bỏ góp ý về phong cách và những điều phải đoán vì diff không cho thấy.
5. **Viết báo cáo** theo [assets/mau-bao-cao.md](assets/mau-bao-cao.md).

## Mức độ

- **Cao:** sai dữ liệu, lộ thông tin, mất quyền kiểm soát, hoặc người dùng không đặt được phòng. Có lỗi Cao thì kết luận là "Cần sửa trước khi merge".
- **Thấp:** nên sửa nhưng không chặn merge, ví dụ thiếu test.

## Ví dụ một lỗi

Diff thêm dòng 42 trong `services/room.py`: `if room.capacity > people:`

> **[Cao] services/room.py:42** Phòng 10 chỗ không nhận nhóm đúng 10 người vì so sánh bằng `>`. Sửa thành `>=`.

## Lưu ý

- Số dòng lấy theo file mới, tính từ phần `@@ ... +dòng_bắt_đầu`.
- Chỉ ghi mã quy tắc (ví dụ DP-1) khi quy tắc đó có trong file đã đọc.
- Không tìm thấy lỗi thì ghi là không có lỗi, không cố tìm thêm cho đủ.
