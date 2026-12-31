---
name: bug-triage
description: Phân loại mức độ nghiêm trọng của bug và tóm tắt nguyên nhân gốc từ log CI.
required_tools: read_file
---

# Skill: Phân loại Bug (BookRoom)

1. Đọc log lỗi bằng tool `read_file`.
2. Đối chiếu quy tắc mức độ nghiêm trọng trong `references/severity.md`.
3. Trả về mức độ (P0/P1/P2) kèm nguyên nhân gốc ngắn gọn.
