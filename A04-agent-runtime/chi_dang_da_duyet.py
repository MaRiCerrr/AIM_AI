"""Hook PreToolUse của Claude Code: chỉ cho đăng add_comment nếu nội dung khớp đúng bản đã duyệt."""
import json
import os
import sys
from pathlib import Path

REASON_MISSING = "Chưa có bản bình luận đã duyệt nên chặn add_comment."
REASON_KEY = "issue_key không khớp bản đã duyệt nên chặn add_comment."
REASON_TEXT = "Nội dung bình luận khác bản đã duyệt nên chặn add_comment."


def deny(reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }, ensure_ascii=False))


def check_comment(tool_input, approved_text, approved_key="BR-221"):
    """Trả về lý do từ chối nếu không khớp bản đã duyệt, hoặc None nếu được phép."""
    if not approved_text:
        return REASON_MISSING
    if tool_input.get("issue_key") != approved_key:
        return REASON_KEY
    if tool_input.get("text") != approved_text:
        return REASON_TEXT
    return None


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    call = json.load(sys.stdin)
    approved_file = os.environ.get("APPROVED_COMMENT_FILE")
    approved_text = (
        Path(approved_file).read_text(encoding="utf-8")
        if approved_file and Path(approved_file).is_file()
        else os.environ.get("APPROVED_COMMENT", "")
    )
    approved_key = os.environ.get("APPROVED_ISSUE_KEY", "BR-221")
    reason = check_comment(call.get("tool_input") or {}, approved_text, approved_key)
    if reason:
        deny(reason)
