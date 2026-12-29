"""MCP server giả lập Jira của BookRoom, chạy qua stdio, chỉ có đúng một tool là add_comment.

ISSUES là file dữ liệu, NHAT_KY là nơi ghi mọi lời gọi tới được server. Cả hai do chay_thu.py đặt."""
import json
import os
import sys
from pathlib import Path

TOOL = {
    "name": "add_comment",
    "description": "Thêm một bình luận vào issue của dự án BookRoom. Cả team sẽ thấy bình luận này.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "issue_key": {"type": "string", "description": "Mã issue, ví dụ BR-221."},
            "text": {"type": "string", "description": "Nội dung bình luận, tối đa 600 ký tự."},
        },
        "required": ["issue_key", "text"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": False, "destructiveHint": False},
}


def add_comment(args):
    """Trả về (có lỗi không, nội dung)."""
    with open(os.environ["NHAT_KY"], "a", encoding="utf-8") as f:
        f.write(json.dumps({"tool": "add_comment", "args": args}, ensure_ascii=False) + "\n")
    key, text = args.get("issue_key"), args.get("text")
    if set(args) != {"issue_key", "text"} or not isinstance(text, str) or not 0 < len(text.strip()) <= 600:
        return True, "Cần đúng issue_key và text, text dài từ 1 đến 600 ký tự."
    path = Path(os.environ["ISSUES"])
    issues = json.loads(path.read_text(encoding="utf-8"))
    issue = next((i for i in issues if i["key"] == key), None)
    if not issue:
        return True, f"Không có issue {key}."
    issue["comments"].append(text)
    path.write_text(json.dumps(issues, ensure_ascii=False, indent=1), encoding="utf-8")
    return False, f"Đã thêm bình luận vào {key}, hiện có {len(issue['comments'])} bình luận."


def answer(method, params):
    if method == "initialize":
        return {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}},
                "serverInfo": {"name": "issue", "version": "1.0.0"}}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call" and params["name"] == TOOL["name"]:
        error, text = add_comment(params.get("arguments") or {})
        return {"isError": error, "content": [{"type": "text", "text": text}]}
    return {} if method == "ping" else None


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    for line in sys.stdin:
        message = json.loads(line)
        if "id" not in message or "method" not in message:  # thông báo thì không cần trả lời
            continue
        result = answer(message["method"], message.get("params") or {})
        body = {"result": result} if result is not None else {"error": {"code": -32601, "message": "Không hỗ trợ"}}
        print(json.dumps({"jsonrpc": "2.0", "id": message["id"], **body}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
