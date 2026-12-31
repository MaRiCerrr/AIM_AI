"""Kiểm tra hợp đồng giao việc (delegation brief), output schema và xác minh bằng chứng code."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re

from tools import TOOL_SCHEMAS

REQUIRED_BRIEF_FIELDS = (
    "brief_id",
    "version",
    "role",
    "delegated_by",
    "delegation_depth",
    "objective",
    "scope",
    "out_of_scope",
    "inputs",
    "allowed_tools",
    "output_format",
    "effort_budget",
    "stop_condition",
    "acceptance_criteria",
    "provenance_requirements",
)

FORBIDDEN_WORKER_TOOLS = frozenset({
    "delegate_task",
    "delegate_subagent",
    "delegate_parallel",
    "spawn_agent",
    "write_file",
    "edit_file",
    "delete_file",
    "run_command",
    "shell_exec",
})

MAX_DELEGATION_DEPTH = 1
ALLOWED_STATUSES = ("completed", "partial", "blocked")
ALLOWED_CONFIDENCE = ("high", "medium", "low")
MIN_SNIPPET_CHARS = 12
MIN_SNIPPET_ALNUM = 6


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_brief(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_brief(brief: dict, base_dir: Path, verify_hashes: bool = True) -> tuple[bool, list[str]]:
    """Xác thực một Delegation Brief có đầy đủ trường, least-privilege tools, budget và hash input."""
    errors: list[str] = []
    if not isinstance(brief, dict):
        return False, ["Brief phải là một JSON object."]

    for field in REQUIRED_BRIEF_FIELDS:
        if field not in brief or brief[field] in (None, "", [], {}):
            errors.append(f"Thiếu trường bắt buộc '{field}' trong bản giao việc.")

    depth = brief.get("delegation_depth")
    if not isinstance(depth, int) or depth < 1 or depth > MAX_DELEGATION_DEPTH:
        errors.append(f"delegation_depth phải là số nguyên trong [1, {MAX_DELEGATION_DEPTH}], nhận {depth!r}.")

    allowed_tools = brief.get("allowed_tools") or []
    if not isinstance(allowed_tools, list) or not allowed_tools:
        errors.append("allowed_tools phải là danh sách không rỗng.")
    else:
        forbidden = sorted(set(allowed_tools) & FORBIDDEN_WORKER_TOOLS)
        if forbidden:
            errors.append(f"Worker không được phép dùng tool bị cấm: {forbidden}.")
        unknown = [t for t in allowed_tools if t not in TOOL_SCHEMAS]
        if unknown:
            errors.append(f"Tool không tồn tại trong kho read-only: {unknown}.")

    budget = brief.get("effort_budget") or {}
    if isinstance(budget, dict):
        for key in ("max_turns", "max_tokens", "max_wall_seconds", "max_retries", "max_delegation_depth"):
            val = budget.get(key)
            if not isinstance(val, int) or val < 0:
                errors.append(f"effort_budget.{key} phải là số nguyên >= 0, nhận {val!r}.")
        if isinstance(budget.get("max_delegation_depth"), int) and budget["max_delegation_depth"] > MAX_DELEGATION_DEPTH:
            errors.append(f"effort_budget.max_delegation_depth vượt trần {MAX_DELEGATION_DEPTH}.")

    out_fmt = brief.get("output_format") or {}
    if isinstance(out_fmt, dict):
        if not out_fmt.get("required_fields"):
            errors.append("output_format.required_fields phải được khai báo.")
        if not out_fmt.get("allowed_statuses"):
            errors.append("output_format.allowed_statuses phải được khai báo rõ trong brief.")
        if out_fmt.get("condensed_only") is not True:
            errors.append("output_format.condensed_only phải là true (worker không trả full transcript).")

    inputs = brief.get("inputs") or []
    if isinstance(inputs, list):
        for item in inputs:
            rel = (item or {}).get("path", "")
            full = (Path(base_dir) / rel).resolve()
            try:
                full.relative_to(Path(base_dir).resolve())
            except ValueError:
                errors.append(f"Input nằm ngoài thư mục bài làm: {rel}")
                continue
            if not full.is_file():
                errors.append(f"File input không tồn tại: {rel}")
                continue
            if verify_hashes:
                expected_sha = item.get("sha256", "")
                actual_sha = file_sha256(full)
                if expected_sha != actual_sha:
                    errors.append(f"SHA-256 của {rel} không khớp (brief={expected_sha[:12]}..., thực tế={actual_sha[:12]}...).")

    return len(errors) == 0, errors


def extract_json_object(text: str) -> dict:
    """Parse JSON object từ output của worker (chịu được markdown code fence)."""
    raw = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", raw)
    if fence:
        raw = fence.group(1)
    else:
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end > start:
            raw = raw[start:end + 1]
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError("JSON gốc không phải object.")
    return obj


def _normalize_ws(text: str) -> str:
    return " ".join((text or "").split())


def validate_output_contract(brief: dict, payload: dict) -> tuple[bool, list[str]]:
    """Coi output worker là untrusted input: kiểm tra đầy đủ schema, phạm vi, provenance."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return False, ["Output worker không phải JSON object."]

    out_fmt = brief["output_format"]
    required_fields = out_fmt["required_fields"]
    finding_required = out_fmt["finding_required_fields"]
    allowed_statuses = set(out_fmt.get("allowed_statuses") or ALLOWED_STATUSES)
    allowed_categories = set(out_fmt.get("allowed_categories") or [])
    allowed_severities = set(out_fmt.get("allowed_severities") or [])

    for key in required_fields:
        if key not in payload or payload[key] is None or payload[key] == "":
            errors.append(f"Thiếu trường '{key}' trong kết quả worker.")

    if payload.get("brief_id") != brief["brief_id"]:
        errors.append(f"brief_id không khớp: kỳ vọng '{brief['brief_id']}', nhận {payload.get('brief_id')!r}.")
    if payload.get("role") != brief["role"]:
        errors.append(f"role không khớp: kỳ vọng '{brief['role']}', nhận {payload.get('role')!r}.")
    if payload.get("status") not in allowed_statuses:
        errors.append(f"status không hợp lệ: {payload.get('status')!r} (cho phép: {sorted(allowed_statuses)}).")

    # Chặn worker đẩy transcript đầy đủ ngược về agent cha
    forbidden_return_keys = {"transcript", "messages", "steps", "full_history", "raw_conversation"}
    leaked = sorted(set(payload.keys()) & forbidden_return_keys)
    if leaked:
        errors.append(f"Output vi phạm condensed_only (chứa trường transcript): {leaked}.")

    prov = payload.get("provenance")
    expected_sha = brief["inputs"][0]["sha256"]
    if not isinstance(prov, dict):
        errors.append("provenance phải là object.")
    else:
        if prov.get("brief_id") != brief["brief_id"]:
            errors.append(f"provenance.brief_id không khớp '{brief['brief_id']}'.")
        if prov.get("input_sha256") != expected_sha:
            errors.append("provenance.input_sha256 không khớp SHA-256 của file input trong brief.")

    findings = payload.get("findings")
    if not isinstance(findings, list) or len(findings) == 0:
        errors.append("findings phải là danh sách không rỗng.")
    else:
        for idx, f in enumerate(findings, start=1):
            if not isinstance(f, dict):
                errors.append(f"findings[{idx}] không phải object.")
                continue
            for fk in finding_required:
                if fk not in f or f[fk] in (None, ""):
                    errors.append(f"findings[{idx}] thiếu trường '{fk}'.")
            cat = f.get("category")
            if allowed_categories and cat not in allowed_categories:
                errors.append(f"findings[{idx}] có category ngoài phạm vi '{cat}' (cho phép: {sorted(allowed_categories)}).")
            sev = f.get("severity")
            if allowed_severities and sev not in allowed_severities:
                errors.append(f"findings[{idx}] có severity không hợp lệ '{sev}'.")
            conf = f.get("confidence")
            if conf not in ALLOWED_CONFIDENCE:
                errors.append(f"findings[{idx}] có confidence không hợp lệ '{conf}'.")
            ls, le = f.get("line_start"), f.get("line_end")
            if not isinstance(ls, int) or not isinstance(le, int) or ls < 1 or le < ls:
                errors.append(f"findings[{idx}] có khoảng dòng không hợp lệ ({ls}..{le}).")

    return len(errors) == 0, errors


def verify_evidence(payload: dict, base_dir: Path) -> tuple[bool, list[dict]]:
    """Hallucination guard: đối chiếu nguyên văn snippet và số dòng của từng finding với file nguồn thật."""
    checks: list[dict] = []
    root = Path(base_dir).resolve()
    findings = payload.get("findings") if isinstance(payload, dict) else []
    if not isinstance(findings, list):
        return False, []

    for f in findings:
        fid = f.get("id", "unknown")
        rel = str(f.get("file", "")).replace("\\", "/").strip()
        ls = f.get("line_start")
        le = f.get("line_end")
        snippet = str(f.get("snippet", "")).strip()

        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            checks.append({"id": fid, "file": rel, "line_start": ls, "line_end": le, "verified": False, "reason": "file ngoài phạm vi base_dir"})
            continue

        if not target.is_file():
            checks.append({"id": fid, "file": rel, "line_start": ls, "line_end": le, "verified": False, "reason": "file không tồn tại"})
            continue

        if not isinstance(ls, int) or not isinstance(le, int) or ls < 1 or le < ls:
            checks.append({"id": fid, "file": rel, "line_start": ls, "line_end": le, "verified": False, "reason": "khoảng dòng không hợp lệ"})
            continue

        lines = target.read_text(encoding="utf-8").splitlines()
        if le > len(lines):
            checks.append({"id": fid, "file": rel, "line_start": ls, "line_end": le, "verified": False, "reason": f"vượt quá tổng số dòng ({len(lines)})"})
            continue

        actual_slice = "\n".join(lines[ls - 1:le])
        norm_actual = _normalize_ws(actual_slice)
        # Bỏ tiền tố số dòng kiểu " 26: ..." nếu worker vô tình dán vào snippet
        cleaned_snippet = _normalize_ws(re.sub(r"(?m)^\s*\d+\s*:\s*", "", snippet))
        alnum_count = sum(ch.isalnum() for ch in cleaned_snippet)
        if not cleaned_snippet:
            ok, reason = False, "snippet bằng chứng rỗng"
        elif len(cleaned_snippet) < MIN_SNIPPET_CHARS and not (cleaned_snippet == norm_actual and len(cleaned_snippet) >= 6):
            ok, reason = False, f"snippet quá ngắn ({len(cleaned_snippet)} ký tự < {MIN_SNIPPET_CHARS}) — không đủ làm bằng chứng"
        elif alnum_count < MIN_SNIPPET_ALNUM:
            ok, reason = False, f"snippet thiếu nội dung thực ({alnum_count} ký tự chữ/số < {MIN_SNIPPET_ALNUM})"
        elif cleaned_snippet not in norm_actual:
            ok, reason = False, "snippet không khớp nội dung tại khoảng dòng đã trích"
        else:
            ok, reason = True, "khớp nguyên văn với file nguồn"
        checks.append({
            "id": fid,
            "file": rel,
            "line_start": ls,
            "line_end": le,
            "verified": ok,
            "reason": reason,
        })

    all_ok = bool(checks) and all(c["verified"] for c in checks)
    return all_ok, checks
