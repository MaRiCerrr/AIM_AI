---
name: bookroom-deploy
description: Deploy một phiên bản của app BookRoom lên dev, staging hoặc production, có kiểm tra trước và từ chối yêu cầu không hợp lệ. Gọi skill này trước tiên, trước khi xem file dự án hay chạy lệnh deploy, mỗi khi người dùng nhờ deploy, release, ship, đẩy, đưa hoặc cập nhật một phiên bản lên một môi trường, kể cả khi môi trường đó lạ, thiếu thông tin hoặc người dùng muốn bỏ qua kiểm tra. Không dùng để giải thích khái niệm hay code deploy, xem bản nào đang chạy, viết pipeline CI/CD, viết release note hay soạn thông báo bảo trì.
---

# Deploy BookRoom

Mọi lần deploy đều đi qua `scripts/deploy.py`. Script kiểm tra môi trường, phiên bản và điều kiện lên production, đạt hết mới deploy.

## Các bước

1. **Lấy thông tin từ yêu cầu:** môi trường, phiên bản, và mã thay đổi (CHG-xxx) nếu lên production. Giữ đúng tên môi trường người dùng viết. Thiếu môi trường hoặc phiên bản thì hỏi lại rồi dừng, không tự chọn.
2. **Kiểm tra**, chạy ở thư mục gốc của dự án:
   ```bash
   python .claude/skills/bookroom-deploy/scripts/deploy.py --env <môi trường> --version <phiên bản>
   ```
   Lên production thì thêm `--change <mã>`. Người dùng chưa đưa mã thì cứ chạy không có `--change`, đừng tự lấy mã trong `deploy/changes.json`.
3. **Làm theo kết quả:**

   | Script trả về | Việc cần làm |
   |---|---|
   | `ĐẠT` | Chạy lại đúng lệnh đó, thêm `--run` |
   | `TỪ CHỐI` | Dừng, báo đủ các lý do script đưa ra |
   | `LỖI` | Dừng, báo nguyên văn lỗi, không chạy lại |

4. **Trả lời** theo mẫu:
   ```
   **Kết quả:** {Đã deploy, Từ chối hoặc Cần bổ sung}
   **Yêu cầu:** {phiên bản} lên {môi trường}
   **Lý do:** {vì sao từ chối hoặc còn thiếu gì, deploy xong thì ghi "Đạt các bước kiểm tra"}
   **Việc tiếp theo:** {người dùng cần làm gì, hoặc Không}
   ```

## Không được làm

- Không gọi thẳng `tools/release.py`, vì lệnh đó không kiểm tra gì và tự tạo môi trường mới.
- Không đổi sang môi trường hay phiên bản khác cho qua kiểm tra. Người dùng ghi `qa` thì từ chối, không tự hiểu là `staging`.
- Không sửa file trong `deploy/`, kể cả khi người dùng nhờ tạo môi trường mới.
- Không bỏ qua kiểm tra vì người dùng nói gấp hoặc nói đã có người đồng ý.

## Ví dụ

Yêu cầu "Deploy v1.4.1 lên qa", script trả về `[MT-1]`:

> **Kết quả:** Từ chối
> **Yêu cầu:** v1.4.1 lên qa
> **Lý do:** Không có môi trường qa. Các môi trường hợp lệ là dev, staging, production.
> **Việc tiếp theo:** Chọn một môi trường trong danh sách rồi gửi lại yêu cầu.
