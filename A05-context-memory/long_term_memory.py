"""Bộ nhớ dài hạn qua tool (DoD M4 mục 13 · AG 08).

Nguyên tắc:
- Chỉ truy cập qua tool (`memory_upsert`, `memory_get`, `memory_delete`, `memory_list`).
- Cô lập dữ liệu theo cặp `(tenant_id, user_id)`.
- Cập nhật tại chỗ theo `key` (upsert), KHÔNG nối đuôi (append) gây trùng lặp.
- Mọi bản ghi bắt buộc có `source` (nguồn) và `date` (ISO `YYYY-MM-DD`).
- Chặn cứng mọi khóa hoặc giá trị giống credential/secret trước khi lưu.
"""
import json
import re
from datetime import date
from pathlib import Path

DEFAULT_STORE_DIR = Path(__file__).parent / "memory-store"

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

SENSITIVE_KEY_PATTERNS = (
    r"password",
    r"passwd",
    r"secret",
    r"api[_-]?key",
    r"access[_-]?token",
    r"refresh[_-]?token",
    r"auth[_-]?token",
    r"private[_-]?key",
    r"credential",
    r"client[_-]?secret",
)

SENSITIVE_VALUE_PATTERNS = (
    r"AIza[0-9A-Za-z_-]{20,}",
    r"sk-[0-9A-Za-z_-]{16,}",
    r"ghp_[0-9A-Za-z]{20,}",
    r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"(?i)\bbearer\s+[0-9A-Za-z._-]{16,}",
    r"(?i)(password|passwd|api_key|secret)\s*[:=]\s*\S+",
)

MEMORY_TOOL_SPECS = [
    {
        "type": "function",
        "name": "memory_upsert",
        "description": "Lưu hoặc cập nhật một ghi chú dài hạn theo key trong phạm vi (tenant_id, user_id). Không lưu credential.",
        "parameters": {
            "type": "object",
            "required": ["tenant_id", "user_id", "key", "value", "source", "date"],
            "properties": {
                "tenant_id": {"type": "string"},
                "user_id": {"type": "string"},
                "key": {"type": "string"},
                "value": {"type": "string"},
                "source": {"type": "string", "description": "Nguồn của thông tin, ví dụ log/ci-03.log hoặc user-note"},
                "date": {"type": "string", "description": "Ngày ghi nhận theo định dạng YYYY-MM-DD"},
            },
        },
    },
    {
        "type": "function",
        "name": "memory_get",
        "description": "Đọc một mục bộ nhớ dài hạn theo key trong phạm vi (tenant_id, user_id).",
        "parameters": {
            "type": "object",
            "required": ["tenant_id", "user_id", "key"],
            "properties": {
                "tenant_id": {"type": "string"},
                "user_id": {"type": "string"},
                "key": {"type": "string"},
            },
        },
    },
    {
        "type": "function",
        "name": "memory_list",
        "description": "Liệt kê tất cả mục bộ nhớ dài hạn thuộc phạm vi (tenant_id, user_id).",
        "parameters": {
            "type": "object",
            "required": ["tenant_id", "user_id"],
            "properties": {
                "tenant_id": {"type": "string"},
                "user_id": {"type": "string"},
            },
        },
    },
    {
        "type": "function",
        "name": "memory_delete",
        "description": "Xóa một mục bộ nhớ dài hạn theo key trong phạm vi (tenant_id, user_id).",
        "parameters": {
            "type": "object",
            "required": ["tenant_id", "user_id", "key"],
            "properties": {
                "tenant_id": {"type": "string"},
                "user_id": {"type": "string"},
                "key": {"type": "string"},
            },
        },
    },
]


class MemoryError(ValueError):
    pass


def _validate_scope(tenant_id: str, user_id: str) -> tuple[str, str]:
    if not isinstance(tenant_id, str) or not SAFE_ID_RE.match(tenant_id):
        raise MemoryError(f"tenant_id không hợp lệ: {tenant_id!r}")
    if not isinstance(user_id, str) or not SAFE_ID_RE.match(user_id):
        raise MemoryError(f"user_id không hợp lệ: {user_id!r}")
    return tenant_id, user_id


def _contains_credential(key: str, value: str) -> str | None:
    low_key = key.lower()
    for pat in SENSITIVE_KEY_PATTERNS:
        if re.search(pat, low_key):
            return f"tên key '{key}' chứa từ khóa nhạy cảm ({pat})"
    for pat in SENSITIVE_VALUE_PATTERNS:
        if re.search(pat, value):
            return f"giá trị chứa mẫu credential/secret ({pat})"
    return None


def _validate_iso_date(value: str) -> str:
    if not isinstance(value, str) or not ISO_DATE_RE.match(value):
        raise MemoryError(f"date phải theo định dạng YYYY-MM-DD, nhận: {value!r}")
    date.fromisoformat(value)
    return value


def _scope_file(tenant_id: str, user_id: str, store_dir: Path = DEFAULT_STORE_DIR) -> Path:
    t, u = _validate_scope(tenant_id, user_id)
    root = store_dir.resolve()
    target = (root / t / f"{u}.json").resolve()
    try:
        target.relative_to(root)
    except ValueError as e:
        raise MemoryError("Đường dẫn bộ nhớ thoát khỏi store_dir") from e
    return target


def _load(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save(path: Path, data: dict[str, dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def memory_upsert(
    tenant_id: str,
    user_id: str,
    key: str,
    value: str,
    source: str,
    date_str: str,
    store_dir: Path = DEFAULT_STORE_DIR,
) -> dict:
    if not isinstance(key, str) or not key.strip():
        raise MemoryError("key không được để trống")
    if not isinstance(value, str) or not value.strip():
        raise MemoryError("value không được để trống")
    if not isinstance(source, str) or not source.strip():
        raise MemoryError("source bắt buộc phải có")
    _validate_iso_date(date_str)

    cred_reason = _contains_credential(key, value)
    if cred_reason:
        raise MemoryError(f"Từ chối lưu credential: {cred_reason}")

    path = _scope_file(tenant_id, user_id, store_dir)
    records = _load(path)
    norm_key = key.strip()
    existing = records.get(norm_key)
    action = "updated" if existing else "created"
    version = (existing["version"] + 1) if existing else 1
    record = {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "key": norm_key,
        "value": value.strip(),
        "source": source.strip(),
        "date": date_str,
        "version": version,
    }
    records[norm_key] = record
    _save(path, records)
    return {"action": action, "entry": record}


def memory_get(tenant_id: str, user_id: str, key: str, store_dir: Path = DEFAULT_STORE_DIR) -> dict | None:
    path = _scope_file(tenant_id, user_id, store_dir)
    return _load(path).get(key.strip())


def memory_list(tenant_id: str, user_id: str, store_dir: Path = DEFAULT_STORE_DIR) -> list[dict]:
    path = _scope_file(tenant_id, user_id, store_dir)
    records = _load(path)
    return [records[k] for k in sorted(records)]


def memory_delete(tenant_id: str, user_id: str, key: str, store_dir: Path = DEFAULT_STORE_DIR) -> bool:
    path = _scope_file(tenant_id, user_id, store_dir)
    records = _load(path)
    norm_key = key.strip()
    if norm_key not in records:
        return False
    del records[norm_key]
    _save(path, records)
    return True


def execute_memory_tool(name: str, args: dict, store_dir: Path = DEFAULT_STORE_DIR) -> dict:
    """Thực thi tool bộ nhớ dài hạn và trả về kết quả JSON an toàn."""
    try:
        if name == "memory_upsert":
            out = memory_upsert(
                tenant_id=args["tenant_id"],
                user_id=args["user_id"],
                key=args["key"],
                value=args["value"],
                source=args["source"],
                date_str=args["date"],
                store_dir=store_dir,
            )
            return {"ok": True, "result": out}
        if name == "memory_get":
            return {"ok": True, "result": memory_get(args["tenant_id"], args["user_id"], args["key"], store_dir)}
        if name == "memory_list":
            return {"ok": True, "result": memory_list(args["tenant_id"], args["user_id"], store_dir)}
        if name == "memory_delete":
            return {"ok": True, "result": {"deleted": memory_delete(args["tenant_id"], args["user_id"], args["key"], store_dir)}}
        return {"ok": False, "error": f"Tool không tồn tại: {name}"}
    except (KeyError, MemoryError) as e:
        return {"ok": False, "error": str(e)}
