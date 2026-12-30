"""Connector issue BookRoom, có kiểm tra quyền. Chỉ chạy qua Streamable HTTP tại http://127.0.0.1:8000/mcp

Mỗi lần gọi phải kèm token. Token còn hạn, cấp cho đúng server này và có đúng quyền thì tool mới chạy.
Server chỉ giữ SHA-256 của token, đọc từ biến môi trường BOOKROOM_TOKENS. chay_thu.py tạo token và bật server."""
import functools
import hashlib
import json
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

URL = "http://127.0.0.1:8000/mcp"
HERE = Path(__file__).parent
ISSUES = Path(os.environ.get("BOOKROOM_ISSUES", HERE / "issues.json"))
AUDIT = Path(os.environ.get("BOOKROOM_AUDIT", HERE / "nhat-ky.jsonl"))
DONE = Path(os.environ.get("BOOKROOM_DONE", HERE / "lenh-ghi.json"))  # các lệnh ghi đã chạy, để gọi lại không ghi hai lần
# {sha256 của token: {"client_id", "scopes", "resource", "expires_at"}}. Thiếu biến này thì mọi token đều bị từ chối
TOKENS = json.loads(os.environ.get("BOOKROOM_TOKENS", "{}"))
TOOL_SCOPES: dict[str, str] = {}
MAX_FOUND = 5
KEY_PATTERN = "^BR-[0-9]+$"
IssueKey = Annotated[str, Field(json_schema_extra={"pattern": KEY_PATTERN}, description=(
    "Mã issue, gồm BR- và số thứ tự. Chép đúng số người dùng viết, không tự sửa."))]
IdempotencyKey = Annotated[str, Field(min_length=8, max_length=64, description=(
    "Mã chống ghi trùng, tự đặt, mỗi thao tác mới một mã mới. Gọi lại cùng thao tác vì lỗi mạng thì dùng lại mã cũ."))]
write_lock = threading.Lock()


class ScopedMCPServer(MCPServer):
    """Chỉ trả về các tool mà token hiện tại có đủ scope."""

    async def list_tools(self):
        token = get_access_token()
        scopes = set(token.scopes) if token is not None else set()
        return [t for t in await super().list_tools() if TOOL_SCOPES.get(t.name) in scopes]


class HashedTokenVerifier:
    async def verify_token(self, token: str) -> AccessToken | None:
        info = TOKENS.get(hashlib.sha256(token.encode()).hexdigest())
        if not info or info["expires_at"] < time.time() or info["resource"] != URL:
            audit(info and info["client_id"], None, {}, None, "deny", "rejected: invalid_token")
            return None
        return AccessToken(token=token, **info)


server = ScopedMCPServer(
    "bookroom-issues", version="2.0.0",
    instructions="Tra cứu issue của dự án BookRoom. Quyền do token quyết định, bị từ chối thì báo người dùng.",
    token_verifier=HashedTokenVerifier(),
    auth=AuthSettings(issuer_url="https://auth.bookroom.example", resource_server_url=URL,
                      validate_token_resource=True,  # token cấp cho server khác thì từ chối
                      scopes_supported=["issues:read"]))  # client chỉ được gợi ý xin quyền đọc


def audit(client_id, tool, args, scope, decision, outcome=None):
    """Ghi ai gọi gì, quyết định phân quyền và kết quả thực hiện. Không ghi token."""
    line = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "client": client_id, "tool": tool,
            "issue_key": args.get("issue_key"), "scope": scope, "decision": decision}
    if outcome is not None:
        line["outcome"] = outcome
    with AUDIT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def run_once(fn, client_id, args, scope):
    """Chạy lệnh ghi đúng một lần cho mỗi idempotency_key. Trả về (kết quả, outcome)."""
    slot = f"{client_id}/{args['idempotency_key']}"
    call = [fn.__name__, {k: v for k, v in args.items() if k != "idempotency_key"}]
    with write_lock:
        done = json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else {}
        if slot in done:
            if done[slot]["call"] != call:
                raise ToolError("idempotency_key này đã dùng cho thao tác khác. Hãy đặt mã mới cho thao tác mới.")
            return done[slot]["result"], "duplicate_idempotency_key"
        result = fn(**args)
        done[slot] = {"call": call, "result": result}
        DONE.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        return result, "ok"


def tool(scope, **hints):
    """Đăng ký tool kèm quyền bắt buộc. Quyền được kiểm tra trước khi tool chạy. Tool ghi bắt buộc có idempotency_key."""
    def register(fn):
        TOOL_SCOPES[fn.__name__] = scope

        @functools.wraps(fn)
        def checked(**args):
            token = get_access_token()
            client_id = token and token.client_id
            allowed = token is not None and scope in token.scopes
            if not allowed:
                audit(client_id, fn.__name__, args, scope, "deny", "rejected: insufficient_scope")
                raise ToolError(f"Từ chối {fn.__name__}: kết nối này không có quyền {scope}. "
                                "Không gọi lại. Báo người dùng rằng thao tác chưa được thực hiện.")
            try:
                if hints["read_only_hint"]:
                    result, outcome = fn(**args), "ok"
                else:
                    result, outcome = run_once(fn, client_id, args, scope)
            except ToolError as e:
                audit(client_id, fn.__name__, args, scope, "allow", f"error: {e}")
                raise
            audit(client_id, fn.__name__, args, scope, "allow", outcome)
            return result
        return server.tool(annotations=ToolAnnotations(open_world_hint=False, **hints))(checked)
    return register


def load_issues():
    return {i["key"]: i for i in json.loads(ISSUES.read_text(encoding="utf-8"))}


def save_issues(issues):
    ISSUES.write_text(json.dumps(list(issues.values()), ensure_ascii=False, indent=1), encoding="utf-8")


def find_issue(issues, issue_key):
    if not re.fullmatch(KEY_PATTERN, issue_key):  # tự kiểm tra để câu lỗi dễ hiểu hơn câu của thư viện
        raise ToolError(f"issue_key \"{issue_key}\" sai định dạng. Mã issue gồm BR- và số thứ tự, ví dụ BR-203.")
    if issue_key not in issues:
        raise ToolError(f"Không có issue {issue_key} trong dự án BookRoom. Nhờ người dùng kiểm tra lại mã.")
    issue = issues[issue_key]
    if "merged_into" in issue:
        raise ToolError(f"{issue_key} đã được gộp vào {issue['merged_into']}. Hãy dùng mã {issue['merged_into']}.")
    return issue


@tool("issues:read", read_only_hint=True)
def search_issues(
    keyword: Annotated[str, Field(description="Từ khóa tiếng Việt có trong tên issue, ví dụ: đặt phòng.")] = "",
    status: Annotated[Literal["todo", "in_progress", "blocked", "done"] | None,
                      Field(description="Trạng thái cần lọc.")] = None,
) -> dict:
    """Tìm issue trong dự án BookRoom theo tên hoặc trạng thái.

    Dùng khi chưa có mã issue, hoặc muốn xem danh sách. Đã có mã thì dùng get_issue_status.
    Cần ít nhất một trong hai tham số. Trả về total và tối đa 5 issue (key, title, status).
    total lớn hơn số issue trả về thì báo người dùng tổng số và nói danh sách chưa đủ."""
    words = keyword.casefold().split()
    if not words and not status:
        raise ToolError("Cần keyword hoặc status. Hãy gọi lại với ít nhất một tham số.")
    found = [{k: i[k] for k in ("key", "title", "status")} for i in load_issues().values() if "merged_into" not in i
             and all(w in i["title"].casefold() for w in words) and status in (None, i["status"])]
    return {"total": len(found), "issues": found[:MAX_FOUND]}


@tool("issues:read", read_only_hint=True)
def get_issue_status(issue_key: IssueKey) -> dict:
    """Tra trạng thái hiện tại của một issue. Dùng khi đã có mã, chưa biết mã thì dùng search_issues.

    Trả về key, title, status, assignee (người phụ trách, null nếu chưa giao),
    updated_at (ngày cập nhật cuối, không phải ngày hoàn thành) và blocked_by (mã issue đang chặn, hoặc null)."""
    return find_issue(load_issues(), issue_key)


@tool("issues:comment", read_only_hint=False, destructive_hint=False)
def add_comment(issue_key: IssueKey, text: Annotated[str, Field(min_length=1, max_length=500, description="Nội dung bình luận.")],
                idempotency_key: IdempotencyKey) -> dict:
    """Thêm một bình luận vào issue. Chỉ dùng khi người dùng yêu cầu. Trả về key và số bình luận hiện có."""
    issues = load_issues()
    comments = find_issue(issues, issue_key).setdefault("comments", [])
    comments.append(text)
    save_issues(issues)
    return {"key": issue_key, "comments": len(comments)}


@tool("issues:delete", read_only_hint=False, destructive_hint=True)
def delete_issue(issue_key: IssueKey, idempotency_key: IdempotencyKey) -> dict:
    """Xóa vĩnh viễn một issue, không khôi phục được. Chỉ dùng khi người dùng yêu cầu rõ mã issue. Trả về mã đã xóa."""
    issues = load_issues()
    find_issue(issues, issue_key)
    del issues[issue_key]
    save_issues(issues)
    return {"deleted": issue_key}


if __name__ == "__main__":
    server.run("streamable-http")
