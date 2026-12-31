# Log chạy thử Harness H01

Cấu hình sử dụng: `harness-config.json` (khớp với `.claude/settings.json` và `pre_tool_use_hook.py`).
Các phản hồi model bên dưới là giả lập xác định (offline); xem phiên live Gemini tại `log-live.md` và phiên Codex CLI tại `log-codex-cli.md`.

| Kịch bản | Trạng thái dừng | Số lượt | Token | Chi phí (USD) | Tool đã thực thi | Ghi chú |
|---|---|---:|---:|---:|---|---|
| 1. Happy path (allow → thực thi → end_turn) | `end_turn` | 2 | 200 | 0.0009 | read_log(ci-run-42.log) | Lỗi do AssertionError 200 != 500 tại booking_api.py:88. |
| 2. Deny wildcard (`Bash(rm *)`) | `denied` | 1 | 55 | 0.0002 | *(không chạy)* | Harness từ chối 'Bash': Tool 'Bash' khớp danh sách deny |
| 3. PreToolUse Hook (`.env.production` & traversal `..`) | `denied` | 1 | 55 | 0.0002 | *(không chạy)* | Harness từ chối 'read_log': Hook PreToolUse chặn 'read_log': đường dẫn thoát khỏi workspace ('../../.env.production') |
| 4. Hook không false positive (query nhắc 'secrets') | `end_turn` | 2 | 110 | 0.0004 | search_issues(rotate secrets guide) | Tìm thấy ISSUE-204, không bị hook chặn nhầm. |
| 5. Ask / HITL (`add_comment` hợp lệ cần người duyệt) | `approval_required` | 1 | 75 | 0.0003 | *(không chạy)* | Cần người duyệt trước khi chạy 'add_comment'. |
| 6. Limit (`repeated_call` chặn model gọi lặp tool) | `repeated_call` | 3 | 135 | 0.0006 | search_issues(500 booking), search_issues(500 booking) | Dừng do model lặp lời gọi 'search_issues'. |
