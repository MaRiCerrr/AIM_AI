"""Harness minh họa vòng đời skill 3 tầng & chẩn đoán lỗi qua log (M8 · H02).

Chuỗi sự kiện ghi vết:
  1. `skill_discovered`        (Level 1: quét frontmatter name, description, required_tools)
  2. `skill_selected`          (model chọn skill dựa trên Level 1 metadata)
  3. `skill_loaded`            (Level 2: nạp toàn văn SKILL.md)
  4. `skill_permission_check`  (so khớp required_tools với quyền của harness)
  5. `skill_reference_loaded`  (Level 3: nạp references/* theo nhu cầu, chống traversal)
  6. `skill_script_executed`   (Level 3: chạy scripts/* nếu harness có tool `run_script`)
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class SkillMeta:
    name: str
    description: str
    skill_md: Path
    required_tools: tuple[str, ...] = ()

    @property
    def root_dir(self) -> Path:
        return self.skill_md.parent


@dataclass
class SkillRunResult:
    status: str  # ok | not_discovered | not_selected | load_failed | missing_tool_or_permission | script_failed
    selected_skill: str | None
    level1_chars: int
    level2_chars: int
    level3_chars: int
    output: str
    events: list[dict[str, Any]] = field(default_factory=list)


def _parse_frontmatter(text: str) -> dict[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.DOTALL)
    if not m:
        return {}
    data: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def _log(events: list[dict[str, Any]], event_type: str, **fields: Any) -> None:
    events.append({"ts_ms": int(time.time() * 1000), "event": event_type, **fields})


def diagnose_trace(events: list[dict[str, Any]], expected_skill: str) -> str:
    """Lần ngược log để trả lời 4 câu hỏi debug: tìm thấy? chọn? nạp? đủ quyền/tool?"""
    discovered = any(e["event"] == "skill_discovered" and e.get("skill") == expected_skill and e.get("ok") for e in events)
    if not discovered:
        return "not_discovered"

    selected = any(e["event"] == "skill_selected" and e.get("skill") == expected_skill for e in events)
    if not selected:
        return "not_selected"

    loaded = any(e["event"] == "skill_loaded" and e.get("skill") == expected_skill and e.get("ok") for e in events)
    ref_failed = any(e["event"] == "skill_reference_loaded" and e.get("skill") == expected_skill and not e.get("ok") for e in events)
    if not loaded or ref_failed:
        return "load_failed"

    perm_failed = any(e["event"] == "skill_permission_check" and e.get("skill") == expected_skill and not e.get("ok") for e in events)
    if perm_failed:
        return "missing_tool_or_permission"

    script_failed = any(e["event"] == "skill_script_executed" and e.get("skill") == expected_skill and not e.get("ok") for e in events)
    if script_failed:
        return "script_failed"

    return "ok"


class SkillHarness:
    """Harness phát hiện, chọn, nạp 3 tầng và kiểm tra quyền skill."""

    def __init__(self, skills_root: Path, *, allowed_tools: set[str]) -> None:
        self.skills_root = skills_root
        self.allowed_tools = set(allowed_tools)
        self.catalog: dict[str, SkillMeta] = {}

    def discover(self, events: list[dict[str, Any]]) -> list[SkillMeta]:
        """Level 1: quét thư mục skill và chỉ giữ các SKILL.md có đủ name + description."""
        self.catalog.clear()
        if not self.skills_root.exists():
            return []
        for skill_md in sorted(self.skills_root.rglob("SKILL.md")):
            text = skill_md.read_text(encoding="utf-8", errors="ignore")
            fm = _parse_frontmatter(text)
            name = fm.get("name", "")
            desc = fm.get("description", "")
            if not name or not desc:
                _log(events, "skill_discovered", level=1, skill=skill_md.parent.name, ok=False, reason="Thiếu frontmatter name hoặc description")
                continue
            if name in self.catalog:
                _log(events, "skill_discovered", level=1, skill=name, ok=False, reason=f"Trùng tên skill '{name}' trong thư mục {skill_md.parent.name}")
                continue
            req_raw = fm.get("required_tools", "")
            req_tools = tuple(t.strip() for t in req_raw.split(",") if t.strip())
            meta = SkillMeta(name=name, description=desc, skill_md=skill_md, required_tools=req_tools)
            self.catalog[name] = meta
            _log(events, "skill_discovered", level=1, skill=name, ok=True, required_tools=list(req_tools))
        return list(self.catalog.values())

    @staticmethod
    def _safe_child(base_dir: Path, rel_path: str) -> Path:
        base = base_dir.resolve()
        target = (base / rel_path).resolve()
        if not target.is_relative_to(base):
            raise ValueError(f"Đường dẫn vượt ngoài thư mục skill: {rel_path}")
        return target

    def run(
        self,
        task: str,
        selector_fn: Callable[[str, list[dict[str, Any]]], str | None],
        *,
        reference_path: str | None = None,
        script_path: str | None = None,
        script_input: Any = None,
    ) -> SkillRunResult:
        events: list[dict[str, Any]] = []
        metas = self.discover(events)
        level1_payload = [{"name": m.name, "description": m.description} for m in metas]
        level1_chars = len(json.dumps(level1_payload, ensure_ascii=False))

        chosen = selector_fn(task, level1_payload)
        if not chosen or chosen not in self.catalog:
            _log(events, "skill_selected", skill=chosen, ok=False, reason="Model không chọn skill hợp lệ nào")
            status = "not_discovered" if (chosen and any(e["event"] == "skill_discovered" and not e.get("ok") and e.get("skill") == chosen for e in events)) else "not_selected"
            return SkillRunResult(status, chosen, level1_chars, 0, 0, "Không kích hoạt skill.", events)

        _log(events, "skill_selected", skill=chosen, ok=True)
        meta = self.catalog[chosen]

        # Level 2: nạp SKILL.md
        try:
            body = meta.skill_md.read_text(encoding="utf-8")
            level2_chars = len(body)
            _log(events, "skill_loaded", level=2, skill=chosen, ok=True, chars=level2_chars)
        except Exception as exc:  # noqa: BLE001
            _log(events, "skill_loaded", level=2, skill=chosen, ok=False, error=str(exc))
            return SkillRunResult("load_failed", chosen, level1_chars, 0, 0, f"Lỗi nạp SKILL.md: {exc}", events)

        # Kiểm tra quyền: skill KHÔNG bao giờ vượt quyền của harness
        missing_tools = [t for t in meta.required_tools if t not in self.allowed_tools]
        if missing_tools:
            _log(events, "skill_permission_check", skill=chosen, ok=False, missing_tools=missing_tools)
            return SkillRunResult(
                "missing_tool_or_permission",
                chosen,
                level1_chars,
                level2_chars,
                0,
                f"Harness thiếu tool/quyền mà skill yêu cầu: {missing_tools}",
                events,
            )
        _log(events, "skill_permission_check", skill=chosen, ok=True, allowed_tools=sorted(self.allowed_tools))

        level3_chars = 0
        output_parts: list[str] = []

        # Level 3a: nạp tài liệu phụ theo nhu cầu
        if reference_path:
            try:
                ref_file = self._safe_child(meta.root_dir, reference_path)
                ref_text = ref_file.read_text(encoding="utf-8")
                level3_chars += len(ref_text)
                _log(events, "skill_reference_loaded", level=3, skill=chosen, path=reference_path, ok=True, chars=len(ref_text))
                output_parts.append(ref_text.strip().splitlines()[0])
            except FileNotFoundError:
                msg = f"Không tìm thấy file reference: {reference_path}"
                _log(events, "skill_reference_loaded", level=3, skill=chosen, path=reference_path, ok=False, error=msg)
                return SkillRunResult("load_failed", chosen, level1_chars, level2_chars, level3_chars, msg, events)
            except Exception as exc:  # noqa: BLE001
                _log(events, "skill_reference_loaded", level=3, skill=chosen, path=reference_path, ok=False, error=str(exc))
                return SkillRunResult("load_failed", chosen, level1_chars, level2_chars, level3_chars, f"Lỗi nạp reference: {exc}", events)

        # Level 3b: chạy script phụ qua tool run_script của harness
        if script_path:
            try:
                script_file = self._safe_child(meta.root_dir, script_path)
                proc = subprocess.run(
                    [sys.executable, "-B", str(script_file)],
                    input=json.dumps(script_input) if script_input is not None else "",
                    text=True,
                    capture_output=True,
                    timeout=5,
                    check=False,
                )
                ok = proc.returncode == 0
                stdout = proc.stdout.strip()
                level3_chars += len(stdout)
                _log(events, "skill_script_executed", level=3, skill=chosen, path=script_path, ok=ok, returncode=proc.returncode)
                if not ok:
                    return SkillRunResult("script_failed", chosen, level1_chars, level2_chars, level3_chars, proc.stderr.strip() or f"Script thoát mã {proc.returncode}", events)
                output_parts.append(stdout)
            except Exception as exc:  # noqa: BLE001
                _log(events, "skill_script_executed", level=3, skill=chosen, path=script_path, ok=False, error=str(exc))
                return SkillRunResult("script_failed", chosen, level1_chars, level2_chars, level3_chars, str(exc), events)

        return SkillRunResult("ok", chosen, level1_chars, level2_chars, level3_chars, " ; ".join(output_parts) or "Đã nạp skill.", events)


def write_jsonl(events: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for item in events:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
