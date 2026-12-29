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
        "Cần ít nhất một trong hai tham số keyword hoặc status. "
        f"Trả về JSON gồm total (số issue tìm thấy), offset (vị trí bắt đầu), "
        f"issues (tối đa {MAX_FOUND}, mỗi issue có key, title, status), "
        "has_more (còn issue chưa xem hay không) và next_offset (số truyền vào offset để xem tiếp, hoặc null nếu đã hết). "
        "total bằng 0 là không có issue nào khớp. "
        "Khi has_more là true, gọi lại với offset bằng next_offset nếu người dùng cần xem đủ, "
        "hoặc báo tổng số và nói danh sách chưa đủ."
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
            "offset": {
                "type": "integer",
                "minimum": 0,
                "description": "Vị trí bắt đầu (mặc định 0) để xem tiếp phần còn lại. Lấy từ next_offset của lần gọi trước.",
            },
        },
        "required": [],
        "additionalProperties": False,
    },
}


class DataError(Exception):
    """Lỗi đọc hoặc kiểm tra dữ liệu issue."""


def load_issues():
    try:
        data = json.loads(ISSUES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise DataError(
            f"Không đọc được dữ liệu issue ({e.__class__.__name__}). "
            "Hãy báo người dùng dữ liệu đang lỗi, không tự đoán trạng thái và không gọi lại tool."
        ) from None
    if not isinstance(data, list):
        raise DataError(
            "Dữ liệu issue bị hỏng (không phải danh sách). "
            "Hãy báo người dùng dữ liệu đang lỗi, không tự đoán trạng thái và không gọi lại tool."
        )
    for item in data:
        valid_merged = isinstance(item, dict) and isinstance(item.get("key"), str) and isinstance(item.get("merged_into"), str)
        valid_issue = (
            isinstance(item, dict)
            and isinstance(item.get("key"), str)
            and isinstance(item.get("title"), str)
            and isinstance(item.get("status"), str)
        )
        if not (valid_merged or valid_issue):
            raise DataError(
                "Dữ liệu issue bị hỏng (thiếu hoặc sai kiểu trường bắt buộc). "
                "Hãy báo người dùng dữ liệu đang lỗi, không tự đoán trạng thái và không gọi lại tool."
            )
    return data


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


def search_issues(keyword="", status=None, offset=0):
    words = keyword.casefold().split()
    if not words and not status:
        raise LookupError("Cần keyword hoặc status. Hãy gọi lại với ít nhất một tham số.")
    found = [{k: i[k] for k in ("key", "title", "status")} for i in load_issues() if "merged_into" not in i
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
        expected_type = field.get("type", "string")
        if expected_type == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                return f"{name} phải là integer, đang nhận {json.dumps(value)}. {field['description']}"
            if "minimum" in field and value < field["minimum"]:
                return f"{name} phải >= {field['minimum']}, đang nhận {value}. {field['description']}"
        else:
            if not isinstance(value, str):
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
    except (LookupError, DataError) as e:
        return str(e), True
