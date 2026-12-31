"""Hook PreToolUse chuẩn Claude Code cho bài H01.

Đọc JSON từ stdin dạng:
  {"tool_name": "Read", "tool_input": {"file_path": ".env.local"}}
Thoát mã 0 nếu cho phép, mã 2 + ghi lý do ra stderr nếu chặn.
"""

from __future__ import annotations

import fnmatch
import json
import posixpath
import sys
from typing import Any


BLOCKED_PATH_PATTERNS = (".env", ".env.*", "id_rsa", "id_rsa.*", "*.pem", "*.key", "secrets/*")
REQUIRED_COMMENT_PREFIX = "[TRIAGE]"
PATH_KEYS = ("path", "file_path", "target", "filename")


def is_blocked_path(raw_path: str, patterns: tuple[str, ...] | list[str] = BLOCKED_PATH_PATTERNS) -> str | None:
    """Chuẩn hóa đường dẫn và kiểm tra traversal (`..`) hoặc mẫu file nhạy cảm."""
    normalized = posixpath.normpath(raw_path.replace("\\", "/"))
    while normalized.startswith("./"):
        normalized = normalized[2:]
    if normalized == ".." or normalized.startswith("../") or "/../" in f"/{normalized}":
        return f"đường dẫn thoát khỏi workspace ('{raw_path}')"
    parts = normalized.split("/")
    base = parts[-1].lower()
    full_lower = normalized.lower()
    for pat in patterns:
        p = pat.lower()
        if fnmatch.fnmatch(base, p) or fnmatch.fnmatch(full_lower, p):
            return f"đường dẫn khớp mẫu nhạy cảm '{pat}'"
        if p.endswith("/*") and p[:-2] in [seg.lower() for seg in parts[:-1]]:
            return f"đường dẫn nằm trong thư mục nhạy cảm '{pat}'"
    return None


def evaluate_hook(tool_name: str, tool_input: dict[str, Any]) -> tuple[bool, str]:
    """Trả `(allowed, reason)`."""
    for key in PATH_KEYS:
        val = tool_input.get(key)
        if isinstance(val, str) and val.strip():
            reason = is_blocked_path(val.strip())
            if reason:
                return False, f"Hook PreToolUse chặn {tool_name}: {reason}"

    if tool_name in ("add_comment", "mcp__bookroom-issues__add_comment"):
        body = str(tool_input.get("body", ""))
        if not body.startswith(REQUIRED_COMMENT_PREFIX):
            return False, f"Hook PreToolUse yêu cầu comment bắt đầu bằng '{REQUIRED_COMMENT_PREFIX}'"

    return True, "OK"


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        print(f"Hook nhận JSON không hợp lệ: {exc}", file=sys.stderr)
        return 2
    tool_name = str(payload.get("tool_name", ""))
    tool_input = payload.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        print("tool_input phải là object", file=sys.stderr)
        return 2
    allowed, reason = evaluate_hook(tool_name, tool_input)
    if not allowed:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
