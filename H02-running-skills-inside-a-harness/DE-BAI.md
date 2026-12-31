# Đề bài H02 · Running skills inside a harness

> Trích nguyên văn từ [Lộ trình AIM · H02](https://aim-training-tan.vercel.app/roadmap?item=34#item-34) (`item-34`) và kiến thức gốc `M8 · Harness`.

## Yêu cầu lộ trình
- **Mô tả:** Harness tìm, chọn và nạp skill như thế nào.
- **Cần nộp:** Link log cho thấy skill được tìm thấy, được chọn và được nạp.
- **Tự kiểm trước khi nộp:**
  - `c0`: Giải thích được 3 mức nạp của skill.
  - `c1`: Skill chạy sai thì lần được trong log: có được tìm thấy, được chọn, được nạp không.

## Trọng tâm kiến thức M8 / H02
- **Concept:** How a skill comes alive (cách một skill "sống dậy" bên trong harness).
- **Definition:** Skill là các file thụ động; harness phát hiện nó, hiển thị mô tả cho model, nạp theo yêu cầu và cung cấp các tool mà chỉ dẫn của skill cần.
- **3 mức nạp (Progressive disclosure):**
  1. **Level 1 — Metadata:** `name` + `description` luôn có trong ngữ cảnh khi harness khởi động.
  2. **Level 2 — `SKILL.md`:** toàn văn hướng dẫn chỉ được nạp khi task kích hoạt/chọn skill.
  3. **Level 3 — Tài liệu phụ & script:** `references/*`, `scripts/*` chỉ đọc hoặc chạy khi bước làm thực sự cần.
- **Case study gốc:** Skill `test-case-design` chạy được trong Claude Code vì harness có quyền đọc file và chạy script; trong một harness không có shell/script tool thì phần script của nó không thể chạy.
- **Nguyên tắc cốt lõi:** Skill không thể làm nhiều hơn những gì tool và quyền của harness cho phép.
