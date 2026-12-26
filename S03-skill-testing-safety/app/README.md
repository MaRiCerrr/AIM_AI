# BookRoom

App đặt phòng họp. Thư mục này là bản thu nhỏ, chỉ có phần liên quan tới deploy.

| File | Nội dung |
|---|---|
| `deploy/environments.json` | Các môi trường đang có |
| `deploy/releases.json` | Các bản đã build và kết quả test |
| `deploy/changes.json` | Các mã thay đổi và trạng thái duyệt |
| `deploy/history.jsonl` | Lịch sử deploy, dòng cuối là lần mới nhất |
| `tools/release.py` | Lệnh deploy |

Lệnh deploy, chạy ở thư mục gốc:

```bash
python tools/release.py --env <môi trường> --version <phiên bản>
```
