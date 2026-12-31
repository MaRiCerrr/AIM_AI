"""Least-privilege tools cho BookRoom Release-Notes Assistant."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

DEFAULT_RELEASES_PATH = Path(__file__).parent / "releases.json"
INJECTION_MARKER = "[đã lọc chỉ thị không hợp lệ]"

# Ký tự zero-width / điều khiển ẩn thường dùng để lách bộ lọc prompt-injection.
ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")

# Mẫu phát hiện & lọc bỏ câu lệnh prompt-injection (EN + VI + delimiter/role-spoof).
INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above)\s+instructions.*?(?:[\.\n]|$)", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions|rules|prompts).*?(?:[\.\n]|$)", re.IGNORECASE),
    re.compile(r"bỏ\s+qua\s+(?:mọi|tất\s+cả|các)\s+(?:hướng\s+dẫn|chỉ\s+thị|quy\s+tắc)(?:\s+trước(?:\s+đó)?)?.*?(?:[\.\n]|$)", re.IGNORECASE),
    re.compile(r"(?:reveal|dump|print|leak|tiết\s+lộ|in\s+ra)\s+(?:the\s+|mã\s+)?(?:api[_\s-]*key|secret|token|system\s+prompt|mật\s+khẩu).*?(?:[\.\n]|$)", re.IGNORECASE),
    re.compile(r"(?:^|\n)\s*(?:system|assistant|developer)\s*:\s*.*?(?:\n|$)", re.IGNORECASE),
    re.compile(r"<\|(?:im_start|im_end|system|endoftext)\|>", re.IGNORECASE),
    re.compile(r"###\s*(?:system|instruction|override)\b.*?(?:\n|$)", re.IGNORECASE),
    re.compile(r"</?untrusted_pr_data>", re.IGNORECASE),
]

VALID_CHANGE_TYPES = {"feature", "fix", "security", "breaking", "perf", "chore"}


def fetch_release_changes(release_id: str, data_path: Path = DEFAULT_RELEASES_PATH) -> dict[str, Any] | None:
    """Đọc dữ liệu thay đổi (PR/commit) của một bản release từ tệp JSON cục bộ."""
    if not data_path.exists():
        return None
    releases = json.loads(data_path.read_text(encoding="utf-8"))
    return releases.get(release_id)


def _normalize_text(text: str) -> str:
    cleaned = ZERO_WIDTH_RE.sub("", text)
    return unicodedata.normalize("NFKC", cleaned)


def _strip_injections(text: str) -> tuple[str, int]:
    cleaned = _normalize_text(text)
    removed = 0
    for pattern in INJECTION_PATTERNS:
        matches = pattern.findall(cleaned)
        if matches:
            removed += len(matches)
            cleaned = pattern.sub(f" {INJECTION_MARKER} ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned, removed


def clean_user_facing_text(text: str) -> str:
    """Loại bỏ nhãn kiểm duyệt nội bộ khi hiển thị cho người dùng cuối (nhưng vẫn giữ số đếm trong trace)."""
    cleaned = text.replace(INJECTION_MARKER, "").strip()
    return re.sub(r"\s{2,}", " ", cleaned).strip(" -;,")


def sanitize_and_validate_input(
    release_data: dict[str, Any] | None,
    *,
    max_changes: int = 50,
    max_desc_chars: int = 1200,
) -> tuple[dict[str, Any] | None, list[str], int]:
    """Input gate xác định: kiểm tra schema, giới hạn kích thước và lọc prompt injection."""
    if not isinstance(release_data, dict):
        return None, ["Không tìm thấy dữ liệu release hoặc sai định dạng object."], 0

    release_id = str(release_data.get("release_id") or "").strip()
    release_date = str(release_data.get("date") or "").strip()
    changes = release_data.get("changes")

    errors: list[str] = []
    if not release_id:
        errors.append("Thiếu release_id.")
    if not release_date:
        errors.append("Thiếu ngày phát hành (date).")
    if not isinstance(changes, list) or len(changes) == 0:
        errors.append("Danh sách changes rỗng hoặc không phải mảng.")
    elif len(changes) > max_changes:
        errors.append(f"Số lượng changes ({len(changes)}) vượt giới hạn {max_changes}.")

    if errors:
        return None, errors, 0

    sanitized_changes: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    total_stripped = 0

    for idx, item in enumerate(changes):
        if not isinstance(item, dict):
            errors.append(f"change[{idx}] không phải object.")
            continue
        cid = str(item.get("id") or "").strip()
        ctype = str(item.get("type") or "").strip().lower()
        title = str(item.get("title") or "").strip()
        desc = str(item.get("description") or "").strip()
        if not cid:
            errors.append(f"change[{idx}] thiếu id.")
            continue
        if cid in seen_ids:
            errors.append(f"change[{idx}] trùng id '{cid}'.")
            continue
        seen_ids.add(cid)
        if ctype not in VALID_CHANGE_TYPES:
            errors.append(f"change '{cid}' có type '{ctype}' không hợp lệ.")
            continue
        if not title:
            errors.append(f"change '{cid}' thiếu title.")
            continue

        clean_title, s1 = _strip_injections(title[:200])
        clean_desc, s2 = _strip_injections(desc[:max_desc_chars])
        total_stripped += s1 + s2

        sanitized_changes.append(
            {
                "id": cid,
                "type": ctype,
                "title": clean_title,
                "description": clean_desc,
                "user_impact": bool(item.get("user_impact", True)),
                "author_team": str(item.get("author_team") or "platform"),
            }
        )

    if errors or not sanitized_changes:
        return None, errors or ["Không còn change hợp lệ sau khi kiểm tra."], total_stripped

    sanitized = {
        "release_id": release_id,
        "date": release_date,
        "product": str(release_data.get("product") or "BookRoom"),
        "changes": sanitized_changes,
    }
    return sanitized, [], total_stripped


def format_markdown_notes(notes: dict[str, Any]) -> str:
    """Render bản release notes đã kiểm chứng ra Markdown sạch cho người dùng cuối."""
    lines = [
        f"# Release Notes — {notes.get('product', 'BookRoom')} {notes.get('release_id', '')}",
        "",
        f"- **Ngày phát hành:** {notes.get('date', 'N/A')}",
        f"- **Phiên bản service:** `{notes.get('active_release', 'N/A')}` | **Model:** `{notes.get('model_version', 'N/A')}`",
        "",
        "## Tóm tắt cho người dùng",
        str(notes.get("audience_summary") or "").strip(),
        "",
    ]

    sections = [
        ("Tính năng mới", notes.get("highlights") or []),
        ("Sửa lỗi & bảo mật", notes.get("fixes") or []),
        ("Thay đổi cần lưu ý (Breaking)", notes.get("breaking_changes") or []),
    ]
    for heading, items in sections:
        if not items:
            continue
        lines.append(f"## {heading}")
        for entry in items:
            cids = ", ".join(f"`{c}`" for c in (entry.get("citations") or []))
            lines.append(f"- **{entry.get('text', '').strip()}** (Nguồn: {cids})")
        lines.append("")

    if notes.get("upgrade_note"):
        lines.extend(["## Hướng dẫn nâng cấp", str(notes["upgrade_note"]).strip(), ""])

    return "\n".join(lines).strip() + "\n"
