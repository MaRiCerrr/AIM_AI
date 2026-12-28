"""Định nghĩa hai tool tra issue, và phần host kiểm tra lời gọi trước khi chạy."""
import json
import re
from pathlib import Path

ISSUES = Path(__file__).parent / "issues.json"
MAX_FOUND = 5

GET_ISSUE_STATUS = {
    "type": "function",
    "name": "get_issue_status",
    "description": (
        "Tra trạng thái hiện tại của một issue trong dự án BookRoom. "
        "Dùng khi người dùng hỏi một issue đã có mã đang tới đâu, ai làm, hoặc bị chặn bởi issue nào. "
        "Chưa biết mã thì dùng search_issues. Không dùng để tạo hay sửa issue. "
        "Mỗi lần gọi tra một issue, hỏi nhiều issue thì gọi nhiều lần. "
        "Nếu lỗi cho biết mã mới của issue thì tự gọi lại tool với mã đó rồi mới trả lời. "
        "Trả về JSON gồm key, title, status (todo: chưa làm, in_progress: đang làm, blocked: bị chặn, "
        "done: đã xong, không còn ai đang làm), assignee (người phụ trách, null nếu chưa giao), "
        "updated_at (ngày cập nhật cuối, không phải ngày hoàn thành) và blocked_by (mã issue đang chặn, hoặc null)."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "issue_key": {
                "type": "string",
                "pattern": "^BR-[0-9]+$",
                "description": (
                    "Mã issue, gồm BR- và số thứ tự. Chép đúng số người dùng viết, "
                    "kể cả số 0 ở đầu, không tự sửa."
                ),
            }
        },
        "required": ["issue_key"],
        "additionalProperties": False,
    },
}

SEARCH_ISSUES = {
    "type": "function",
    "name": "search_issues",
    "description": (
        "Tìm issue trong dự án BookRoom theo tên hoặc trạng thái. "
        "Dùng khi người dùng chưa đưa mã issue, hoặc muốn xem danh sách. Đã có mã thì dùng get_issue_status. "
        "Cần ít nhất một trong hai tham số. "
        f"Trả về JSON gồm total (số issue tìm thấy) và issues (tối đa {MAX_FOUND}, mỗi issue có key, title, status). "
        "total bằng 0 là không có issue nào khớp. "
        "total lớn hơn số issue trả về thì báo người dùng tổng số và nói danh sách chưa đủ."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "keyword": {
                "type": "string",
                "description": "Từ khóa tiếng Việt có trong tên issue, ví dụ: đặt phòng.",
            },
            "status": {
                "type": "string",
                "enum": ["todo", "in_progress", "blocked", "done"],
                "description": "Trạng thái cần lọc.",
            },
        },
        "required": [],
        "additionalProperties": False,
    },
}


def load_issues():
    return json.loads(ISSUES.read_text(encoding="utf-8"))


def get_issue_status(issue_key):
    issues = {i["key"]: i for i in load_issues()}
    if issue_key not in issues:
        raise LookupError(f"Không có issue {issue_key} trong dự án BookRoom. "
                          "Có thể mã bị gõ nhầm, nhờ người dùng kiểm tra lại, không tự đoán mã khác.")
    issue = issues[issue_key]
    if "merged_into" in issue:
        raise LookupError(f"{issue_key} đã được gộp vào {issue['merged_into']} nên không còn trạng thái riêng. "
                          f"Gọi tiếp get_issue_status với issue_key {issue['merged_into']} trước khi trả lời, "
                          "rồi báo người dùng mã đã đổi. Không bảo người dùng tự tra.")
    return issue


def search_issues(keyword="", status=None):
    words = keyword.casefold().split()
    if not words and not status:
        raise LookupError("Cần keyword hoặc status. Hãy gọi lại với ít nhất một tham số.")
    found = [{k: i[k] for k in ("key", "title", "status")} for i in load_issues() if "merged_into" not in i
             and all(w in i["title"].casefold() for w in words) and status in (None, i["status"])]
    return {"total": len(found), "issues": found[:MAX_FOUND]}


TOOLS = {"get_issue_status": (GET_ISSUE_STATUS, get_issue_status),
         "search_issues": (SEARCH_ISSUES, search_issues)}


def check_arguments(schema, args):
    """So tham số với schema. Trả về lý do sai để model sửa được, hoặc None nếu đúng."""
    if not isinstance(args, dict):
        return "Tham số phải là một object JSON."
    fields = schema["properties"]
    for name in schema["required"]:
        if name not in args:
            return f"Thiếu tham số bắt buộc {name}. {fields[name]['description']}"
    for name, value in args.items():
        if name not in fields:
            return f"Tool không có tham số {name}. Chỉ nhận: {', '.join(fields)}."
        field = fields[name]
        if not isinstance(value, str):  # hai tool này chỉ có tham số kiểu string
            return f"{name} phải là string, đang nhận {json.dumps(value)}. {field['description']}"
        if "pattern" in field and not re.fullmatch(field["pattern"], value):
            return (f"{name} \"{value}\" sai định dạng, phải khớp {field['pattern']}. {field['description']} "
                    "Nếu người dùng viết sai mã thì hỏi lại họ, không tự sửa.")
        if "enum" in field and value not in field["enum"]:
            return f"{name} \"{value}\" không hợp lệ. Chỉ nhận: {', '.join(field['enum'])}."
    return None


def is_mentioned(issue_key, question, results):
    """Mã phải do người dùng nhắc tới (BR-202, br-202 hoặc 202), hoặc có trong kết quả tool trước đó."""
    number = issue_key.split("-")[1]
    return bool(re.search(rf"(?<!\d){number}(?!\d)", question) or re.search(rf"{issue_key}(?!\d)", results))


def run_tool(name, args, question, results=""):
    """Kiểm tra lời gọi model đề xuất rồi mới chạy. Trả về (kết quả, is_error)."""
    if name not in TOOLS:
        return f"Không có tool {name}. Chỉ có: {', '.join(TOOLS)}.", True
    definition, handler = TOOLS[name]
    problem = check_arguments(definition["parameters"], args)
    if problem:
        return problem, True
    if "issue_key" in args and not is_mentioned(args["issue_key"], question, results):
        return ("Mã này khác mã người dùng viết. Không tự sửa mã, "
                "hãy hỏi lại người dùng mã đúng rồi mới tra."), True
    try:
        return handler(**args), False
    except LookupError as e:
        return str(e), True
