"""Agent cha (supervisor) thực thi ủy quyền theo hợp đồng M02: cô lập ngữ cảnh, giới hạn ngân sách, retry tối đa 1 lần, xác minh bằng chứng."""
from __future__ import annotations

import json
from pathlib import Path
import time

from contracts import (
    extract_json_object,
    validate_brief,
    validate_output_contract,
    verify_evidence,
)
import gemini
from tools import ReadOnlyCodeStore, TOOL_SCHEMAS

HERE = Path(__file__).resolve().parent

PLANTED_DEFECTS = {
    "M02-SEC-01": {
        "sql_injection": ("SEC-01", "SQL injection trong search_rooms"),
        "path_traversal": ("SEC-02", "Path traversal trong export_report"),
        "command_injection": ("SEC-03", "Command injection trong count_export_lines"),
        "hardcoded_secret_or_auth": ("SEC-04", "Hardcoded secret / so sánh token không an toàn"),
    },
    "M02-PERF-01": {
        "n_plus_one_query": ("PERF-01", "N+1 query trong list_rooms_with_bookings"),
        "unbounded_memory_read": ("PERF-02", "Đọc toàn bộ file log vào RAM"),
        "regex_compiled_in_loop": ("PERF-03", "Biên dịch regex lặp lại trong vòng lặp nóng"),
        "quadratic_lookup": ("PERF-04", "Tra cứu list lặp lại O(n^2) trong find_available_rooms"),
    },
}


def build_worker_system_prompt(brief: dict) -> str:
    return (
        f"Bạn là worker chuyên trách '{brief['role']}' nhận nhiệm vụ qua hợp đồng giao việc {brief['brief_id']}.\n"
        f"Quy tắc cứng:\n"
        f"1. CHỈ làm việc trong phạm vi (scope) và tuyệt đối bỏ qua out_of_scope.\n"
        f"2. CHỈ được gọi các tool được cấp phép trong allowed_tools ({', '.join(brief['allowed_tools'])}). "
        f"Không được ủy quyền ngược lại cho agent cha hay tạo worker con.\n"
        f"3. Phải đọc file nguồn thật bằng tool trước khi kết luận; không đoán số dòng hay nội dung code.\n"
        f"4. Chỉ trả về DUY NHẤT một JSON object rút gọn (không kèm transcript hay giải thích dài ngoài JSON), "
        f"khớp chính xác schema yêu cầu trong bản giao việc.\n"
        f"5. Mọi finding bắt buộc trích dẫn đúng file (ví dụ 'target_service/search_service.py'), "
        f"line_start, line_end (1-indexed) và snippet chép nguyên văn từ dòng đã đọc."
    )


def render_brief_prompt(brief: dict, refinement_errors: list[str] | None = None) -> str:
    prompt = (
        "BẢN GIAO VIỆC (DELEGATION BRIEF):\n"
        + json.dumps(brief, ensure_ascii=False, indent=2)
        + "\n\nYêu cầu trả về đúng 1 JSON object có các khóa: "
        + ", ".join(brief["output_format"]["required_fields"])
        + ".\nGiá trị provenance bắt buộc: "
        + json.dumps(
            {
                "brief_id": brief["brief_id"],
                "input_sha256": brief["inputs"][0]["sha256"],
                "source_file": brief["inputs"][0]["path"],
            },
            ensure_ascii=False,
        )
        + "\nLưu ý: `status` phải là một trong "
        + json.dumps(brief["output_format"]["allowed_statuses"], ensure_ascii=False)
        + "; `scope_checked` và `out_of_scope_skipped` là mảng chuỗi mô tả ngắn. "
        + "`stop_reason` ghi rõ lý do dừng (ví dụ 'completed_within_budget')."
    )
    if refinement_errors:
        prompt += (
            "\n\n⚠️ LẦN CHẠY TRƯỚC KHÔNG ĐẠT HỢP ĐỒNG. "
            "Hãy sửa triệt để toàn bộ lỗi sau và trả lại JSON rút gọn đã kiểm chứng:\n- "
            + "\n- ".join(refinement_errors)
        )
    return prompt


def grade_coverage(brief_id: str, payload: dict | None, evidence_checks: list[dict]) -> dict:
    """Chấm mức độ bao phủ lỗi cài sẵn CHỈ tính các finding đã xác minh bằng chứng nguyên văn."""
    expected = PLANTED_DEFECTS.get(brief_id, {})
    verified_ids = {c["id"] for c in evidence_checks if c.get("verified")}
    found_categories: set[str] = set()
    for f in (payload or {}).get("findings") or []:
        if f.get("id") in verified_ids and f.get("category") in expected:
            found_categories.add(f["category"])
    missed = [
        {"category": cat, "code": code, "label": label}
        for cat, (code, label) in expected.items()
        if cat not in found_categories
    ]
    return {
        "caught": len(found_categories),
        "total": len(expected),
        "categories_caught": sorted(found_categories),
        "missed": missed,
    }


def _run_single_attempt(
    brief: dict,
    store: ReadOnlyCodeStore,
    idempotency_key: str,
    refinement_errors: list[str] | None,
    model_fn,
) -> dict:
    budget = brief["effort_budget"]
    max_turns = int(budget["max_turns"])
    max_tokens = int(budget["max_tokens"])
    max_wall = float(budget["max_wall_seconds"])
    allowed_tools = list(brief["allowed_tools"])
    tool_defs = [TOOL_SCHEMAS[t] for t in allowed_tools]

    system = build_worker_system_prompt(brief)
    steps = [{"type": "user_input", "content": [{"type": "text", "text": render_brief_prompt(brief, refinement_errors)}]}]

    total_in = 0
    total_out = 0
    tool_calls = 0
    tool_names_used: list[str] = []
    final_raw = ""
    stop_reason = "max_turns_reached"
    t0 = time.monotonic()

    for turn in range(1, max_turns + 1):
        elapsed = time.monotonic() - t0
        if elapsed >= max_wall:
            stop_reason = "wall_clock_budget_exceeded"
            break
        if (total_in + total_out) >= max_tokens:
            stop_reason = "token_budget_exceeded"
            break

        data = model_fn(system, steps, tool_defs, 2048)
        usage = gemini.extract_usage(data)
        total_in += usage["input_tokens"]
        total_out += usage["output_tokens"]

        reply = data.get("steps") or []
        calls = [s for s in reply if s.get("type") == "function_call"]
        steps += reply

        if not calls:
            parts = [
                c.get("text", "")
                for s in reply
                if s.get("type") == "model_output"
                for c in s.get("content", [])
                if c.get("text")
            ]
            if not parts:
                parts = [
                    item.get("text", "")
                    for item in data.get("outputs") or []
                    if item.get("type") == "text" and item.get("text")
                ]
            final_raw = "\n".join(parts).strip()
            stop_reason = "completed_within_budget"
            break

        for c in calls:
            tname = c.get("name", "")
            targs = c.get("arguments") or {}
            res, is_err = store.execute(tname, targs, allowed_tools)
            tool_calls += 1
            tool_names_used.append(tname)
            steps.append({
                "type": "function_result",
                "call_id": c["id"],
                "name": tname,
                "is_error": is_err,
                "result": res,
            })

    latency_s = round(time.monotonic() - t0, 2)
    return {
        "idempotency_key": idempotency_key,
        "turns_used": min(turn if max_turns > 0 else 0, max_turns) if max_turns > 0 else 0,
        "tool_calls": tool_calls,
        "tool_names_used": sorted(set(tool_names_used)),
        "input_tokens": total_in,
        "output_tokens": total_out,
        "total_tokens": total_in + total_out,
        "latency_s": latency_s,
        "stop_reason": stop_reason,
        "final_raw": final_raw,
    }


def delegate_task(
    brief: dict,
    base_dir: Path = HERE,
    run_id: str = "run-local",
    model_fn=None,
) -> dict:
    """Thực hiện giao việc theo hợp đồng M02: validate brief -> chạy worker cô lập -> verify output & bằng chứng -> retry tối đa 1 lần."""
    brief_ok, brief_errors = validate_brief(brief, base_dir=base_dir, verify_hashes=True)
    if not brief_ok:
        return {
            "brief_id": brief.get("brief_id", "unknown"),
            "role": brief.get("role", "unknown"),
            "status": "rejected_brief",
            "brief_valid": False,
            "brief_errors": brief_errors,
            "attempts": [],
            "condensed_result": None,
            "evidence_checks": [],
            "coverage": {"caught": 0, "total": 0, "categories_caught": [], "missed": []},
        }

    store = ReadOnlyCodeStore(Path(base_dir) / "target_service")
    call_fn = model_fn or gemini.call_model
    max_retries = int(brief["effort_budget"]["max_retries"])
    # Evaluation gateway M5: tối đa 1 lần retry cho worker fail
    effective_max_attempts = 1 + min(max_retries, 1)

    attempts_meta: list[dict] = []
    refinement_errors: list[str] | None = None
    last_payload: dict | None = None
    last_evidence_checks: list[dict] = []
    last_errors: list[str] = []

    for attempt in range(1, effective_max_attempts + 1):
        idem_key = f"{run_id}:{brief['brief_id']}:attempt-{attempt}"
        raw_attempt = _run_single_attempt(brief, store, idem_key, refinement_errors, call_fn)

        parse_err: str | None = None
        payload: dict | None = None
        contract_ok = False
        contract_errors: list[str] = []
        evidence_ok = False
        evidence_checks: list[dict] = []

        if raw_attempt["stop_reason"] == "completed_within_budget":
            try:
                payload = extract_json_object(raw_attempt["final_raw"])
                contract_ok, contract_errors = validate_output_contract(brief, payload)
                # Luôn xác minh bằng chứng độc lập để telemetry evidence_ok khớp với evidence_verified
                evidence_ok, evidence_checks = verify_evidence(payload, base_dir=base_dir)
            except (ValueError, json.JSONDecodeError) as exc:
                parse_err = f"Không parse được JSON rút gọn: {exc}"
                contract_errors = [parse_err]
        else:
            contract_errors = [f"Worker dừng do ngân sách/giới hạn: {raw_attempt['stop_reason']}."]

        ev_errors = [
            f"Finding {c['id']} ({c['file']}:{c['line_start']}-{c['line_end']}) fail bằng chứng: {c['reason']}"
            for c in evidence_checks
            if not c["verified"]
        ]
        all_errors = contract_errors + ev_errors
        passed = contract_ok and evidence_ok

        # Chỉ giữ telemetry rút gọn trong bản ghi của agent cha (KHÔNG lưu transcript đầy đủ).
        attempts_meta.append({
            "attempt": attempt,
            "idempotency_key": raw_attempt["idempotency_key"],
            "turns_used": raw_attempt["turns_used"],
            "tool_calls": raw_attempt["tool_calls"],
            "tool_names_used": raw_attempt["tool_names_used"],
            "input_tokens": raw_attempt["input_tokens"],
            "output_tokens": raw_attempt["output_tokens"],
            "total_tokens": raw_attempt["total_tokens"],
            "latency_s": raw_attempt["latency_s"],
            "stop_reason": raw_attempt["stop_reason"],
            "contract_ok": contract_ok,
            "evidence_ok": evidence_ok,
            "errors": all_errors,
            "passed": passed,
        })

        last_payload = payload
        last_evidence_checks = evidence_checks
        last_errors = all_errors

        if passed:
            break
        refinement_errors = all_errors

    final_passed = bool(attempts_meta and attempts_meta[-1]["passed"])
    verified_count = sum(1 for c in last_evidence_checks if c["verified"])
    total_findings = len(last_evidence_checks)
    coverage = grade_coverage(brief["brief_id"], last_payload, last_evidence_checks)

    return {
        "brief_id": brief["brief_id"],
        "role": brief["role"],
        "status": "accepted" if final_passed else "escalated",
        "brief_valid": True,
        "brief_errors": [],
        "attempts_count": len(attempts_meta),
        "attempts": attempts_meta,
        "total_tokens": sum(a["total_tokens"] for a in attempts_meta),
        "total_input_tokens": sum(a["input_tokens"] for a in attempts_meta),
        "total_output_tokens": sum(a["output_tokens"] for a in attempts_meta),
        "total_latency_s": round(sum(a["latency_s"] for a in attempts_meta), 2),
        "contract_ok": bool(attempts_meta and attempts_meta[-1]["contract_ok"]),
        "evidence_ok": bool(attempts_meta and attempts_meta[-1]["evidence_ok"]),
        "evidence_verified": f"{verified_count}/{total_findings}",
        "final_errors": [] if final_passed else last_errors,
        "condensed_result": last_payload,
        "evidence_checks": last_evidence_checks,
        "coverage": coverage,
    }
