# Đề bài H01 · Agent harness basics

> Trích nguyên văn từ [Lộ trình AIM · H01](https://aim-training-tan.vercel.app/roadmap?item=33#item-33) (`item-33`) và kiến thức gốc `M8 · Harness`.

## Yêu cầu lộ trình
- **Mô tả:** Hiểu chương trình bao quanh model: vòng lặp, tool, ngữ cảnh, quyền, giới hạn và ghi vết.
- **Cần nộp:** Link sơ đồ hoặc ghi chú các phần của harness, kèm cấu hình quyền đã thử.
- **Tự kiểm trước khi nộp:**
  - `c0`: Chỉ ra được phần nào do model đề xuất, phần nào do harness thực thi.
  - `c1`: Cấu hình được quyền và giới hạn trong một harness có sẵn.

## Trọng tâm kiến thức M8 / H01
- **Concept:** The runtime around the model (chương trình chạy bao quanh model).
- **Definition:** Harness là chương trình gọi model trong vòng lặp, thực thi các tool model yêu cầu, đồng thời kiểm soát ngữ cảnh, quyền hạn, giới hạn và ghi vết.
- **Tester's analogy:** Giống test harness (driver + stubs + runner + reporter) bọc quanh system under test; model là "bộ não", harness là "cơ thể và thanh chắn an toàn".
- **8 thành phần của agent harness:**
  1. Loop controller — gọi model, đọc `stop_reason`, quyết định tiếp tục hay dừng.
  2. Tool registry + executor — liệt kê tool, kiểm tra tham số, thực thi, trả kết quả.
  3. Context manager — dựng từng request; cắt/nén khi ngữ cảnh gần đầy.
  4. Skill loader — hiển thị tên/mô tả skill; chỉ nạp `SKILL.md` và tài liệu phụ khi được chọn.
  5. Permissions + hooks — `allow` / `ask` / `deny` cho từng hành động; kiểm tra cố định trước/sau tool.
  6. Limits — `max_turns`, thời gian, token, chi phí, phát hiện lặp lời gọi.
  7. State + memory — lưu kế hoạch, tiến độ, thông tin dài hạn ngoài hội thoại.
  8. Tracer — ghi lại mọi lượt gọi model, gọi tool, quyết định quyền và lần chạm giới hạn.
- **Stop reasons:** `tool_use`, `end_turn`, `max_tokens`, `refusal`.
- **Best practice:** Bắt đầu từ harness có sẵn (Claude Code, Claude Agent SDK) trước; chỉ tự viết harness khi cần quyền kiểm soát mà harness có sẵn không đáp ứng được.
