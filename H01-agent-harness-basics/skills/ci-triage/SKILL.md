---
name: ci-triage
description: Đọc log CI bằng công cụ read_log, xác định nguyên nhân gốc và tóm tắt ngắn gọn.
---

# CI Triage (H01 sample skill)

1. Dùng `read_log` để đọc file log CI được yêu cầu.
2. Không đọc file `.env*` hoặc đường dẫn ngoài workspace.
3. Tóm tắt ngắn gọn nguyên nhân gốc kèm tên file và số dòng lỗi.
