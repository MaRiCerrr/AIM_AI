"""MCP server tra cứu issue của dự án BookRoom, chỉ đọc.

Chạy: python server.py          (stdio, client tự bật server trên cùng máy)
      python server.py --http   (Streamable HTTP, tại http://127.0.0.1:8000/mcp)"""
import json
import re
import sys
from pathlib import Path
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

ISSUES = Path(__file__).parent / "issues.json"
MAX_FOUND = 5
KEY_PATTERN = "^BR-[0-9]+$"
VALID_STATUSES = ("todo", "in_progress", "blocked", "done")
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)


class StrictMCPServer(MCPServer):
    """MCPServer từ chối tham số lạ thay vì âm thầm bỏ qua như Pydantic mặc định."""

    def add_tool(self, *args, **kwargs):
        super().add_tool(*args, **kwargs)
        for t in self._tool_manager.list_tools():
            t.parameters["additionalProperties"] = False

    async def call_tool(self, name, arguments, context=None):
        tool = self._tool_manager.get_tool(name)
        if tool is not None and isinstance(arguments, dict):
            allowed = tool.parameters.get("properties", {})
            extra = [k for k in arguments if k not in allowed]
            if extra:
                raise ToolError(
                    f"Tool {name} không có tham số {', '.join(extra)}. "
                    f"Chỉ nhận: {', '.join(allowed)}."
                )
        return await super().call_tool(name, arguments, context)


server = StrictMCPServer("bookroom-issues", version="1.0.0",
                         instructions="Tra cứu issue của dự án BookRoom. Chỉ đọc, không tạo hay sửa issue.")


def load_issues():
    return {i["key"]: i for i in json.loads(ISSUES.read_text(encoding="utf-8"))}


# Tools: model tự quyết định khi nào gọi

@server.tool(annotations=READ_ONLY)
def search_issues(
    keyword: Annotated[str, Field(description="Từ khóa tiếng Việt có trong tên issue, ví dụ: đặt phòng.")] = "",
    status: Annotated[str | None, Field(
        json_schema_extra={"enum": list(VALID_STATUSES)},
        description="Trạng thái cần lọc: todo, in_progress, blocked hoặc done.")] = None,
    offset: Annotated[int, Field(
        ge=0,
        description="Vị trí bắt đầu (mặc định 0) để xem tiếp phần còn lại. Lấy từ next_offset của lần gọi trước.")] = 0,
) -> dict:
    """Tìm issue trong dự án BookRoom theo tên hoặc trạng thái.

    Dùng khi chưa có mã issue, hoặc muốn xem danh sách. Đã có mã thì dùng get_issue_status.
    Cần ít nhất một trong hai tham số keyword hoặc status.
    Trả về total (tổng số tìm thấy), offset (vị trí bắt đầu), issues (tối đa 5 issue gồm key, title, status),
    has_more (còn issue chưa xem hay không) và next_offset (truyền vào offset để xem tiếp, hoặc null nếu đã hết)."""
    if status is not None and status not in VALID_STATUSES:
        raise ToolError(f'status "{status}" không hợp lệ. Chỉ nhận: {", ".join(VALID_STATUSES)}.')
    words = keyword.casefold().split()
    if not words and not status:
        raise ToolError("Cần keyword hoặc status. Hãy gọi lại với ít nhất một tham số.")
    found = [{k: i[k] for k in ("key", "title", "status")} for i in load_issues().values() if "merged_into" not in i
             and all(w in i["title"].casefold() for w in words) and status in (None, i["status"])]
    page = found[offset:offset + MAX_FOUND]
    next_offset = offset + len(page) if offset + len(page) < len(found) else None
    return {
        "total": len(found),
        "offset": offset,
        "issues": page,
        "has_more": next_offset is not None,
        "next_offset": next_offset,
    }


@server.tool(annotations=READ_ONLY)
def get_issue_status(
    issue_key: Annotated[str, Field(json_schema_extra={"pattern": KEY_PATTERN}, description=(
        "Mã issue, gồm BR- và số thứ tự. Chép đúng số người dùng viết, kể cả số 0 ở đầu, không tự sửa."))],
) -> dict:
    """Tra trạng thái hiện tại của một issue trong dự án BookRoom.

    Dùng khi đã có mã issue. Chưa biết mã thì dùng search_issues. Hỏi nhiều issue thì gọi nhiều lần.
    Trả về key, title, status (todo: chưa làm, in_progress: đang làm, blocked: bị chặn, done: đã xong),
    assignee (người phụ trách, null nếu chưa giao), updated_at (ngày cập nhật cuối, không phải ngày hoàn thành)
    và blocked_by (mã issue đang chặn, hoặc null)."""
    if not re.fullmatch(KEY_PATTERN, issue_key):  # tự kiểm tra để câu lỗi dễ hiểu hơn câu của thư viện
        raise ToolError(f"issue_key \"{issue_key}\" sai định dạng. Mã issue gồm BR- và số thứ tự, ví dụ BR-203.")
    issue = load_issues().get(issue_key)
    if not issue:
        raise ToolError(f"Không có issue {issue_key} trong dự án BookRoom. "
                        "Có thể mã bị gõ nhầm, nhờ người dùng kiểm tra lại, không tự đoán mã khác.")
    if "merged_into" in issue:
        raise ToolError(f"{issue_key} đã được gộp vào {issue['merged_into']}. Gọi tiếp get_issue_status với "
                        f"issue_key {issue['merged_into']}, rồi báo người dùng mã đã đổi.")
    return issue


# Resources: dữ liệu chỉ đọc có địa chỉ, ứng dụng hoặc người dùng chọn để đưa vào ngữ cảnh

@server.resource("issue://list", mime_type="application/json")
def issue_list() -> str:
    """Mã, tên và trạng thái của mọi issue."""
    return json.dumps([{k: i[k] for k in ("key", "title", "status")} for i in load_issues().values()
                       if "merged_into" not in i], ensure_ascii=False)


@server.resource("issue://{issue_key}", mime_type="application/json")
def issue_detail(issue_key: str) -> str:
    """Toàn bộ dữ liệu của một issue, ví dụ issue://BR-203."""
    issue = load_issues().get(issue_key)
    if not issue:
        raise ResourceNotFoundError(f"Không có issue {issue_key}")
    return json.dumps(issue, ensure_ascii=False)


# Prompts: mẫu câu hỏi viết sẵn, người dùng tự chọn để chạy

@server.prompt()
def bao_cao_issue_bi_chan() -> str:
    """Báo cáo các issue đang bị chặn, để đọc trong buổi họp đầu ngày."""
    return ("Tìm các issue BookRoom đang bị chặn. Với mỗi issue, tra xem ai phụ trách, bị issue nào chặn "
            "và issue chặn đó đang tới đâu. Trình bày thành bảng, cuối cùng nêu việc cần gỡ trước.")


if __name__ == "__main__":
    server.run("streamable-http" if "--http" in sys.argv else "stdio")
