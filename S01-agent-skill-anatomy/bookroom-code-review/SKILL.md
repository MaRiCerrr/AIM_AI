---
name: bookroom-code-review
description: Review code theo quy tắc riêng của team BookRoom và trả báo cáo theo mẫu của team. Dùng cho mọi yêu cầu review, soát lỗi, check code hoặc hỏi có merge được không (review, check a patch) trên file .diff, .patch hay pull request trong dự án này, kể cả khi người dùng không nhắc tên BookRoom hoặc chỉ hỏi về bảo mật. Không dùng để giải thích code, viết code, viết test, viết mô tả PR hay phân loại bug report.
---

# Review code BookRoom

Đọc diff, đối chiếu với quy tắc của team và trả báo cáo. Chỉ review, không sửa code.

## Các bước

1. **Lấy diff.** Đọc hết file diff người dùng đưa. Người dùng không nói rõ file nào thì hỏi lại rồi dừng, kể cả khi trong thư mục có sẵn vài file diff.
2. **Chọn tài liệu cần đọc** sau khi đã đọc xong diff, theo các dòng được thêm hoặc sửa:

   | Diff đụng tới | Đọc |
   |---|---|
   | Đặt phòng, trùng lịch, thời gian, hủy phòng | [references/dat-phong.md](references/dat-phong.md) |
   | API endpoint, câu SQL, log, thông tin khách | [references/bao-mat.md](references/bao-mat.md) |
   | Chỉ giao diện, chữ hiển thị, tài liệu | Không cần đọc file nào |

   Diff đụng tới cả hai nhóm thì đọc cả hai. Không mở file của nhóm mà diff không đụng tới.
3. **Tìm lỗi trong các dòng được thêm hoặc sửa.** Xem code có chạy đúng mục đích không, có vi phạm quy tắc vừa đọc không, và logic mới có test chưa. Diff thêm hoặc đổi logic mà không có file test thì ghi vào mục Lỗi, mức Thấp.
4. **Lọc lại.** Chỉ giữ lỗi chỉ ra được dòng code và hậu quả cụ thể. Bỏ góp ý về phong cách. Điều phải đoán vì diff không cho thấy thì không tính là lỗi, ghi vào mục Cần xác nhận.
5. **Viết báo cáo** theo [assets/mau-bao-cao.md](assets/mau-bao-cao.md). Team đọc và so báo cáo theo mẫu này nên cần giữ đúng:
   - Thay các chỗ trong ngoặc `{}` bằng nội dung thật, giữ nguyên tên, thứ tự và định dạng Markdown của các mục.
   - Câu trả lời chỉ gồm báo cáo: mở đầu bằng dòng `## Kết quả review`, kết thúc ở dòng Tài liệu đã đọc. Dòng cuối này chỉ ghi tên file.
   - Không có lỗi thì dưới mục Lỗi chỉ ghi "Không tìm thấy lỗi."

## Mức độ

- **Cao:** sai dữ liệu, lộ thông tin, mất quyền kiểm soát, hoặc người dùng không đặt được phòng. Có lỗi Cao thì kết luận là "Cần sửa trước khi merge".
- **Thấp:** nên sửa nhưng không chặn merge, ví dụ thiếu test.

## Ví dụ một lỗi

Diff thêm dòng 42 trong `services/room.py`: `if room.capacity > people:`

> **[Cao] services/room.py:42** Phòng 10 chỗ không nhận nhóm đúng 10 người vì so sánh bằng `>`. Sửa thành `>=`.

## Lưu ý

- Số dòng là số dòng trong file code mới, đếm từ `+dòng_bắt_đầu` trong phần `@@` và bỏ qua các dòng `-`. Không dùng số dòng của file `.diff`.
- Chỉ ghi mã quy tắc (ví dụ DP-1) khi quy tắc đó có trong file đã đọc.
- Không cố tìm thêm lỗi cho đủ.
