"""Hook PreToolUse của Claude Code: tool Bash chỉ được chạy lệnh test, mọi lệnh khác bị chặn."""
import json
import sys

TEST = "python -B -m unittest"
ALLOWED = {TEST, f"{TEST} 2>&1"}  # 2>&1 chỉ gộp phần báo lỗi vào output
REASON = f"Shell chỉ được chạy đúng lệnh `{TEST}`, không ghép với lệnh khác. Thư mục hiện tại đã là dự án."

if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    call = json.load(sys.stdin)
    if call["tool_input"].get("command") not in ALLOWED:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": REASON}}))
