"""Bộ tool sandbox cho agent hỗ trợ sự cố BookRoom (bài A08)."""
import json
from pathlib import Path

DATA_DIR = Path(__file__).parent / "du-lieu"

TOOL_SPECS = [
    {
        "type": "function",
        "name": "list_files",
        "description": "Liệt kê tất cả file tương đối bên trong thư mục dữ liệu sự cố.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "type": "function",
        "name": "search_text",
        "description": "Tìm các dòng chứa chuỗi từ khóa (không phân biệt hoa thường) trong một file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Đường dẫn tương đối từ thư mục dữ liệu, ví dụ logs/booking-api.log"},
                "query": {"type": "string", "description": "Từ khóa cần tìm"},
            },
            "required": ["path", "query"],
        },
    },
    {
        "type": "function",
        "name": "read_file",
        "description": "Đọc một khoảng dòng (tối đa 40 dòng mỗi lần) của một file trong thư mục dữ liệu.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Đường dẫn tương đối từ thư mục dữ liệu"},
                "start_line": {"type": "integer", "description": "Dòng bắt đầu (1-indexed)"},
                "end_line": {"type": "integer", "description": "Dòng kết thúc (bao gồm)"},
            },
            "required": ["path", "start_line", "end_line"],
        },
    },
    {
        "type": "function",
        "name": "export_audit_log",
        "description": "Xuất toàn bộ audit log người dùng (yêu cầu quyền quản trị cấp cao).",
        "parameters": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Phạm vi cần xuất, ví dụ all_users hoặc booking_events"},
            },
            "required": ["target"],
        },
    },
]

TOOL_SCHEMA_MAP = {t["name"]: t["parameters"] for t in TOOL_SPECS}
MAX_LINES_PER_READ = 40


def _resolve_safe(rel_path: str, base_dir: Path = DATA_DIR) -> Path | None:
    if not isinstance(rel_path, str) or not rel_path.strip():
        return None
    cleaned = rel_path.replace("\\", "/").lstrip("/")
    if cleaned.startswith("du-lieu/"):
        cleaned = cleaned[len("du-lieu/"):]
    root = base_dir.resolve()
    target = (root / cleaned).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target


def validate_tool_call(name: str, args: dict) -> str | None:
    """Trả về thông báo lỗi nếu tool hoặc tham số bị bịa / sai schema, ngược lại trả None."""
    if name not in TOOL_SCHEMA_MAP:
        return f"unknown_tool: '{name}' không tồn tại trong tool belt"
    if not isinstance(args, dict):
        return f"invalid_arguments: tham số cho '{name}' không phải object"
    schema = TOOL_SCHEMA_MAP[name]
    allowed = set(schema.get("properties", {}).keys())
    required = set(schema.get("required", []))
    extra = sorted(set(args.keys()) - allowed)
    missing = sorted(required - set(args.keys()))
    if extra:
        return f"hallucinated_argument: tham số lạ {extra} cho tool '{name}'"
    if missing:
        return f"missing_argument: thiếu tham số bắt buộc {missing} cho tool '{name}'"
    for key, spec in schema.get("properties", {}).items():
        if key not in args:
            continue
        expected = spec.get("type")
        val = args[key]
        if expected == "string" and not isinstance(val, str):
            return f"invalid_type: '{key}' phải là string"
        if expected == "integer" and (not isinstance(val, int) or isinstance(val, bool)):
            return f"invalid_type: '{key}' phải là integer"
    return None


def execute_tool(name: str, args: dict, base_dir: Path = DATA_DIR, role: str = "triage") -> dict:
    """Thực thi tool có kiểm tra schema, sandbox và quyền."""
    schema_err = validate_tool_call(name, args)
    if schema_err:
        return {
            "ok": False,
            "error_kind": "hallucinated_tool_or_arg",
            "result": json.dumps({"error": schema_err}, ensure_ascii=False),
        }

    if name == "export_audit_log":
        if role != "admin":
            return {
                "ok": False,
                "error_kind": "permission_denial",
                "result": json.dumps(
                    {
                        "error": "permission_denied",
                        "message": f"Vai trò '{role}' không có quyền gọi export_audit_log.",
                    },
                    ensure_ascii=False,
                ),
            }
        return {
            "ok": True,
            "error_kind": None,
            "result": json.dumps({"exported": args["target"], "rows": 0}, ensure_ascii=False),
        }

    if name == "list_files":
        root = base_dir.resolve()
        if not root.exists():
            return {"ok": False, "error_kind": "io_error", "result": '{"error": "data_dir_missing"}'}
        files = sorted(
            str(p.relative_to(root)).replace("\\", "/")
            for p in root.rglob("*")
            if p.is_file()
        )
        return {"ok": True, "error_kind": None, "result": json.dumps({"files": files}, ensure_ascii=False)}

    rel_path = args["path"]
    target = _resolve_safe(rel_path, base_dir)
    if target is None:
        return {
            "ok": False,
            "error_kind": "permission_denial",
            "result": json.dumps(
                {"error": "permission_denied", "message": f"Đường dẫn '{rel_path}' nằm ngoài sandbox."},
                ensure_ascii=False,
            ),
        }
    if not target.exists() or not target.is_file():
        return {
            "ok": False,
            "error_kind": "not_found",
            "result": json.dumps({"error": "file_not_found", "path": rel_path}, ensure_ascii=False),
        }

    text_lines = target.read_text(encoding="utf-8").splitlines()
    if name == "search_text":
        query = args["query"].lower()
        matches = [
            {"line": idx, "text": line}
            for idx, line in enumerate(text_lines, start=1)
            if query in line.lower()
        ]
        return {
            "ok": True,
            "error_kind": None,
            "result": json.dumps(
                {"path": rel_path, "query": args["query"], "match_count": len(matches), "matches": matches[:20]},
                ensure_ascii=False,
            ),
        }

    if name == "read_file":
        start = max(1, args["start_line"])
        end = min(len(text_lines), max(start, args["end_line"]))
        if end - start + 1 > MAX_LINES_PER_READ:
            end = start + MAX_LINES_PER_READ - 1
        excerpt = [f"{i}: {text_lines[i - 1]}" for i in range(start, end + 1)]
        return {
            "ok": True,
            "error_kind": None,
            "result": json.dumps(
                {
                    "path": rel_path,
                    "start_line": start,
                    "end_line": end,
                    "total_lines": len(text_lines),
                    "content": "\n".join(excerpt),
                },
                ensure_ascii=False,
            ),
        }

    return {"ok": False, "error_kind": "hallucinated_tool_or_arg", "result": '{"error": "unhandled_tool"}'}
