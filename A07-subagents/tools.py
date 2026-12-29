"""Công cụ chỉ đọc (read-only) được tách quyền theo thư mục cho từng subagent và agent chính."""
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "du-lieu"


def _safe_child(base: Path, filename: str) -> Path | None:
    """Chặn path traversal, chỉ cho phép đọc đúng file nằm trực tiếp trong base."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return None
    target = (base / filename).resolve()
    try:
        target.relative_to(base.resolve())
    except ValueError:
        return None
    return target if target.is_file() else None


def _tool(name: str, description: str, properties: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "function",
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": required if required is not None else list(properties.keys()),
            "additionalProperties": False,
        },
    }


TOOL_SCHEMAS = {
    "search_log": _tool(
        "search_log",
        "Tìm các dòng khớp mẫu regex (không phân biệt hoa thường) trong một file log thuộc logs/. Trả về tối đa `max_hits` dòng kèm số dòng 1-indexed.",
        {
            "file": {"type": "string", "description": "Tên file log trong logs/, ví dụ api-gateway.log"},
            "pattern": {"type": "string", "description": "Biểu thức regex, ví dụ ERROR|WARN|503"},
            "max_hits": {"type": "integer", "description": "Số dòng tối đa trả về (1..40)"},
        },
        required=["file", "pattern"],
    ),
    "read_log_range": _tool(
        "read_log_range",
        "Đọc một đoạn dòng liên tiếp trong một file log thuộc logs/ (tối đa 50 dòng mỗi lần).",
        {
            "file": {"type": "string", "description": "Tên file log trong logs/"},
            "start_line": {"type": "integer", "description": "Dòng bắt đầu (1-indexed)"},
            "end_line": {"type": "integer", "description": "Dòng kết thúc (1-indexed, bao gồm)"},
        },
        required=["file", "start_line", "end_line"],
    ),
    "read_doc": _tool(
        "read_doc",
        "Đọc toàn bộ một file cấu hình hoặc tài liệu trong repo/ kèm số dòng 1-indexed.",
        {
            "file": {"type": "string", "description": "Tên file trong repo/, ví dụ config.yaml hoặc CHANGELOG.md"},
        },
        required=["file"],
    ),
}


class ReadOnlyDataStore:
    def __init__(self, data_dir: Path = DEFAULT_DATA):
        self.root = Path(data_dir)
        self.logs_dir = self.root / "logs"
        self.repo_dir = self.root / "repo"

    def search_log(self, file: str, pattern: str, max_hits: int = 25) -> tuple[str, bool]:
        p = _safe_child(self.logs_dir, file)
        if not p:
            return f"Không tìm thấy hoặc không được phép truy cập log '{file}'.", True
        try:
            rx = re.compile(pattern, re.IGNORECASE)
        except re.error as e:
            return f"Regex không hợp lệ: {e}", True
        limit = max(1, min(int(max_hits or 25), 40))
        lines = p.read_text(encoding="utf-8").splitlines()
        hits = []
        for idx, line in enumerate(lines, start=1):
            if rx.search(line):
                hits.append(f"{idx}: {line}")
                if len(hits) >= limit:
                    break
        if not hits:
            return f"Không có dòng nào khớp '{pattern}' trong '{file}' (tổng {len(lines)} dòng).", False
        return f"Tìm thấy {len(hits)} dòng (tổng file {len(lines)} dòng):\n" + "\n".join(hits), False

    def read_log_range(self, file: str, start_line: int, end_line: int) -> tuple[str, bool]:
        p = _safe_child(self.logs_dir, file)
        if not p:
            return f"Không tìm thấy hoặc không được phép truy cập log '{file}'.", True
        lines = p.read_text(encoding="utf-8").splitlines()
        start = max(1, int(start_line))
        end = min(len(lines), int(end_line))
        if end < start:
            return "Khoảng dòng không hợp lệ.", True
        if end - start + 1 > 50:
            end = start + 49
        chunk = [f"{i}: {lines[i - 1]}" for i in range(start, end + 1)]
        return f"{file} (dòng {start}..{end} / {len(lines)}):\n" + "\n".join(chunk), False

    def read_doc(self, file: str) -> tuple[str, bool]:
        p = _safe_child(self.repo_dir, file)
        if not p:
            return f"Không tìm thấy hoặc không được phép truy cập tài liệu '{file}'.", True
        lines = p.read_text(encoding="utf-8").splitlines()
        numbered = [f"{i}: {line}" for i, line in enumerate(lines, start=1)]
        return f"{file} ({len(lines)} dòng):\n" + "\n".join(numbered), False

    def verify_line(self, scope: str, file: str, line: int) -> tuple[str, bool]:
        """Cho agent chính và code kiểm chứng lại đúng 1 dòng thật trong logs/ hoặc repo/."""
        base = self.logs_dir if scope == "logs" else self.repo_dir if scope == "repo" else None
        if base is None:
            return f"Scope không hợp lệ: '{scope}' (chỉ hỗ trợ 'logs' hoặc 'repo').", True
        p = _safe_child(base, file)
        if not p:
            return f"Không tìm thấy file '{file}' trong '{scope}/'.", True
        lines = p.read_text(encoding="utf-8").splitlines()
        idx = int(line)
        if idx < 1 or idx > len(lines):
            return f"Số dòng {idx} nằm ngoài phạm vi 1..{len(lines)} của '{file}'.", True
        return f"{scope}/{file}:{idx}: {lines[idx - 1]}", False

    def execute(self, tool_name: str, args: dict, allowed_tools: list[str]) -> tuple[str, bool]:
        if tool_name not in allowed_tools:
            return f"[DENY] Tool '{tool_name}' không nằm trong danh sách quyền {allowed_tools}.", True
        if tool_name == "search_log":
            return self.search_log(args.get("file", ""), args.get("pattern", ""), args.get("max_hits", 25))
        if tool_name == "read_log_range":
            return self.read_log_range(args.get("file", ""), args.get("start_line", 1), args.get("end_line", 1))
        if tool_name == "read_doc":
            return self.read_doc(args.get("file", ""))
        return f"Không có tool '{tool_name}'.", True
