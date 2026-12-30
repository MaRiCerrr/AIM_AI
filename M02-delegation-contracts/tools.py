"""Công cụ chỉ đọc (read-only) giới hạn chặt trong thư mục target_service/ cho worker M02."""
from __future__ import annotations

from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
TARGET_ROOT = (HERE / "target_service").resolve()
MAX_LINES_PER_READ = 120
MAX_SEARCH_HITS = 40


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
    "read_file_lines": _tool(
        "read_file_lines",
        "Đọc một đoạn dòng trong file thuộc target_service/ kèm số dòng 1-indexed.",
        {
            "file": {"type": "string", "description": "Đường dẫn tương đối trong target_service/, ví dụ search_service.py"},
            "start_line": {"type": "integer", "description": "Dòng bắt đầu (1-indexed)"},
            "end_line": {"type": "integer", "description": "Dòng kết thúc (1-indexed, bao gồm)"},
        },
        required=["file", "start_line", "end_line"],
    ),
    "search_code": _tool(
        "search_code",
        "Tìm các dòng khớp biểu thức regex (không phân biệt hoa thường) trong file thuộc target_service/.",
        {
            "file": {"type": "string", "description": "Đường dẫn tương đối trong target_service/, ví dụ search_service.py"},
            "pattern": {"type": "string", "description": "Biểu thức regex cần tìm"},
            "max_hits": {"type": "integer", "description": "Số dòng tối đa trả về (1..40)"},
        },
        required=["file", "pattern"],
    ),
}


def _resolve_target(filename: str, base_dir: Path = TARGET_ROOT) -> Path | None:
    """Chặn path traversal và chỉ cho phép đọc file nằm trong base_dir."""
    if not isinstance(filename, str) or not filename.strip():
        return None
    normalized = filename.replace("\\", "/").strip()
    if normalized.startswith("target_service/"):
        normalized = normalized[len("target_service/"):]
    if ".." in normalized.split("/") or normalized.startswith("/"):
        return None
    root = base_dir.resolve()
    target = (root / normalized).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target if target.is_file() else None


class ReadOnlyCodeStore:
    """Kho code chỉ đọc phục vụ tool execution cho worker."""

    def __init__(self, base_dir: Path = TARGET_ROOT):
        self.base_dir = Path(base_dir).resolve()

    def execute(self, tool_name: str, args: dict, allowed_tools: list[str] | tuple[str, ...]) -> tuple[str, bool]:
        if tool_name not in allowed_tools:
            return f"TOOL_DENIED: '{tool_name}' không nằm trong allowed_tools của hợp đồng.", True
        if tool_name == "read_file_lines":
            return self.read_file_lines(
                args.get("file", ""),
                args.get("start_line", 1),
                args.get("end_line", 50),
            )
        if tool_name == "search_code":
            return self.search_code(
                args.get("file", ""),
                args.get("pattern", ""),
                args.get("max_hits", 20),
            )
        return f"UNKNOWN_TOOL: '{tool_name}'", True

    def read_file_lines(self, file: str, start_line: int, end_line: int) -> tuple[str, bool]:
        target = _resolve_target(file, self.base_dir)
        if target is None:
            return f"ACCESS_DENIED_OR_NOT_FOUND: không được phép đọc '{file}'.", True
        try:
            start = max(1, int(start_line))
            end = max(start, int(end_line))
        except (TypeError, ValueError):
            return "INVALID_ARGS: start_line và end_line phải là số nguyên.", True
        end = min(end, start + MAX_LINES_PER_READ - 1)
        lines = target.read_text(encoding="utf-8").splitlines()
        total = len(lines)
        if start > total:
            return f"RANGE_ERROR: file chỉ có {total} dòng.", True
        clipped_end = min(end, total)
        out = [f"{i:3d}: {lines[i - 1]}" for i in range(start, clipped_end + 1)]
        header = f"# {target.name} (lines {start}-{clipped_end} of {total})"
        return header + "\n" + "\n".join(out), False

    def search_code(self, file: str, pattern: str, max_hits: int = 20) -> tuple[str, bool]:
        target = _resolve_target(file, self.base_dir)
        if target is None:
            return f"ACCESS_DENIED_OR_NOT_FOUND: không được phép đọc '{file}'.", True
        try:
            regex = re.compile(str(pattern), re.IGNORECASE)
        except re.error as exc:
            return f"INVALID_REGEX: {exc}", True
        try:
            limit = max(1, min(MAX_SEARCH_HITS, int(max_hits)))
        except (TypeError, ValueError):
            limit = 20
        lines = target.read_text(encoding="utf-8").splitlines()
        hits = []
        for idx, line in enumerate(lines, start=1):
            if regex.search(line):
                hits.append(f"{idx:3d}: {line}")
                if len(hits) >= limit:
                    break
        if not hits:
            return f"# Không có dòng nào khớp '{pattern}' trong {target.name}.", False
        return f"# {len(hits)} dòng khớp '{pattern}' trong {target.name}:\n" + "\n".join(hits), False
