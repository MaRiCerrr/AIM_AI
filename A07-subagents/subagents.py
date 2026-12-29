"""Nạp cấu hình subagent từ Markdown frontmatter, chạy cô lập ngữ cảnh và xác minh kết quả."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import re
import time

import gemini
from tools import ReadOnlyDataStore, TOOL_SCHEMAS

HERE = Path(__file__).resolve().parent
SUBAGENTS_DIR = HERE / "subagents"
FORBIDDEN_SUBAGENT_TOOLS = {"delegate_parallel", "delegate_single", "delegate_subagent"}
MAX_DEPTH = 1


@dataclass(frozen=True)
class SubagentSpec:
    name: str
    description: str
    tools: tuple[str, ...]
    model: str
    system_prompt: str
    source_path: str


def _extract_json(text: str) -> dict:
    raw = text.strip()
    m = re.search(r"```(?:json)?\s*(\{[\s\S]*\})\s*```", raw)
    if m:
        raw = m.group(1)
    else:
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end > start:
            raw = raw[start:end + 1]
    return json.loads(raw)


def _usage_tokens(data: dict) -> tuple[int, int]:
    u = data.get("usage") or {}
    inp = u.get("total_input_tokens") or u.get("input_tokens") or 0
    out = u.get("total_output_tokens") or u.get("output_tokens") or 0
    return int(inp), int(out)


def load_subagent_spec(path: Path) -> SubagentSpec:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.name}: thiếu YAML frontmatter")
    _, _, rest = text.partition("---\n")
    front, sep, body = rest.partition("\n---\n")
    if not sep:
        raise ValueError(f"{path.name}: frontmatter không đóng bằng ---")
    meta = {}
    for line in front.splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    name = meta.get("name", "")
    description = meta.get("description", "")
    tools = tuple(t.strip() for t in meta.get("tools", "").split(",") if t.strip())
    model = meta.get("model") or gemini.MODEL
    if not name or not description or not tools:
        raise ValueError(f"{path.name}: cần đủ name, description, tools trong frontmatter")
    forbidden = set(tools) & FORBIDDEN_SUBAGENT_TOOLS
    if forbidden:
        raise ValueError(f"{path.name}: subagent không được phép có tool giao việc tiếp ({sorted(forbidden)})")
    unknown = [t for t in tools if t not in TOOL_SCHEMAS]
    if unknown:
        raise ValueError(f"{path.name}: tool không tồn tại {unknown}")
    return SubagentSpec(
        name=name,
        description=description,
        tools=tools,
        model=model,
        system_prompt=body.strip(),
        source_path=str(path),
    )


def load_all_specs(directory: Path = SUBAGENTS_DIR) -> dict[str, SubagentSpec]:
    specs = {}
    for p in sorted(Path(directory).glob("*.md")):
        spec = load_subagent_spec(p)
        specs[spec.name] = spec
    return specs


def verify_schema(agent_name: str, payload: dict) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return False, ["Output không phải JSON object."]

    if agent_name == "log-investigator":
        required = ["log_file", "severity", "error_signature", "first_seen", "root_cause", "evidence", "confidence", "recommended_check"]
        for key in required:
            if key not in payload or payload[key] in (None, ""):
                errors.append(f"Thiếu trường '{key}'.")
        if payload.get("severity") not in ("critical", "high", "medium", "low"):
            errors.append(f"severity không hợp lệ: {payload.get('severity')!r}.")
        if payload.get("confidence") not in ("high", "medium", "low"):
            errors.append(f"confidence không hợp lệ: {payload.get('confidence')!r}.")
        ev = payload.get("evidence")
        if not isinstance(ev, list) or not ev:
            errors.append("evidence phải là danh sách không rỗng.")
        else:
            for i, item in enumerate(ev):
                if not isinstance(item, dict) or not isinstance(item.get("line"), int) or not item.get("excerpt"):
                    errors.append(f"evidence[{i}] phải có line (int) và excerpt (str).")

    elif agent_name == "config-auditor":
        required = ["version", "matches_log_symptom", "relevant_findings", "conclusion"]
        for key in required:
            if key not in payload:
                errors.append(f"Thiếu trường '{key}'.")
        if not isinstance(payload.get("matches_log_symptom"), bool):
            errors.append("matches_log_symptom phải là bool.")
        findings = payload.get("relevant_findings")
        if not isinstance(findings, list) or not findings:
            errors.append("relevant_findings phải là danh sách không rỗng.")
        else:
            for i, item in enumerate(findings):
                if (
                    not isinstance(item, dict)
                    or not item.get("file")
                    or not isinstance(item.get("line"), int)
                    or not item.get("excerpt")
                    or not item.get("note")
                ):
                    errors.append(f"relevant_findings[{i}] thiếu file/line/excerpt/note hợp lệ.")
    else:
        errors.append(f"Không có bộ kiểm schema cho subagent '{agent_name}'.")

    return len(errors) == 0, errors


def verify_evidence(agent_name: str, payload: dict, store: ReadOnlyDataStore) -> tuple[bool, list[dict]]:
    """Đối chiếu từng trích dẫn (line, excerpt) với file thật để chặn bịa đặt."""
    checks: list[dict] = []
    if agent_name == "log-investigator":
        log_file = payload.get("log_file", "")
        for item in payload.get("evidence") or []:
            line_no = item.get("line")
            excerpt = str(item.get("excerpt", "")).strip()
            actual, is_err = store.verify_line("logs", log_file, line_no)
            ok = (not is_err) and (excerpt in actual)
            checks.append({
                "scope": "logs",
                "file": log_file,
                "line": line_no,
                "excerpt": excerpt,
                "ok": ok,
                "actual_line": actual if not is_err else None,
                "reason": "khớp nguyên văn" if ok else (actual if is_err else "excerpt không xuất hiện trên dòng đã trích"),
            })
    elif agent_name == "config-auditor":
        for item in payload.get("relevant_findings") or []:
            doc_file = item.get("file", "")
            line_no = item.get("line")
            excerpt = str(item.get("excerpt", "")).strip()
            actual, is_err = store.verify_line("repo", doc_file, line_no)
            ok = (not is_err) and (excerpt in actual)
            checks.append({
                "scope": "repo",
                "file": doc_file,
                "line": line_no,
                "excerpt": excerpt,
                "ok": ok,
                "actual_line": actual if not is_err else None,
                "reason": "khớp nguyên văn" if ok else (actual if is_err else "excerpt không xuất hiện trên dòng đã trích"),
            })
    return bool(checks) and all(c["ok"] for c in checks), checks


def run_subagent(
    spec: SubagentSpec,
    brief: str,
    store: ReadOnlyDataStore,
    depth: int = 1,
    max_turns: int = 8,
    model_fn=None,
) -> dict:
    """Chạy một subagent trong ngữ cảnh MỚI HOÀN TOÀN (isolated context)."""
    if depth > MAX_DEPTH:
        raise ValueError(f"Vượt độ sâu delegation tối đa ({MAX_DEPTH}).")

    call_fn = model_fn or gemini.call_model
    allowed_tools = list(spec.tools)
    tool_defs = [TOOL_SCHEMAS[t] for t in allowed_tools]

    # Ngữ cảnh cô lập: chỉ chứa duy nhất brief của lần giao việc này.
    steps = [{"type": "user_input", "content": [{"type": "text", "text": brief}]}]
    tool_trace: list[dict] = []
    total_in = 0
    total_out = 0
    t0 = time.monotonic()
    final_raw = ""

    for turn in range(1, max_turns + 1):
        data = call_fn(spec.system_prompt, steps, tool_defs, 1024, model=spec.model)
        inp, out = _usage_tokens(data)
        total_in += inp
        total_out += out
        reply = data.get("steps") or []
        calls = [s for s in reply if s.get("type") == "function_call"]
        steps += reply

        if not calls:
            final_raw = "".join(
                c.get("text", "")
                for s in reply
                if s.get("type") == "model_output"
                for c in s.get("content", [])
            )
            break

        for c in calls:
            tname = c["name"]
            targs = c.get("arguments") or {}
            res, is_err = store.execute(tname, targs, allowed_tools)
            tool_trace.append({
                "turn": turn,
                "tool": tname,
                "arguments": targs,
                "is_error": is_err,
                "result_chars": len(res),
            })
            steps.append({
                "type": "function_result",
                "call_id": c["id"],
                "name": tname,
                "is_error": is_err,
                "result": res,
            })

    duration_ms = int((time.monotonic() - t0) * 1000)
    try:
        parsed = _extract_json(final_raw)
        schema_ok, schema_errors = verify_schema(spec.name, parsed)
    except ValueError as e:
        parsed = None
        schema_ok, schema_errors = False, [f"Không parse được JSON: {e}"]

    evidence_ok, evidence_checks = (False, [])
    if parsed is not None and schema_ok:
        evidence_ok, evidence_checks = verify_evidence(spec.name, parsed, store)

    return {
        "subagent": spec.name,
        "depth": depth,
        "brief": brief,
        "allowed_tools": allowed_tools,
        "context_isolated": True,
        "turns": len(tool_trace) + 1,
        "tool_trace": tool_trace,
        "duration_ms": duration_ms,
        "input_tokens": total_in,
        "output_tokens": total_out,
        "summary": parsed,
        "raw_output": final_raw,
        "schema_ok": schema_ok,
        "schema_errors": schema_errors,
        "evidence_ok": evidence_ok,
        "evidence_checks": evidence_checks,
        "raw_tool_chars": sum(t["result_chars"] for t in tool_trace),
        "summary_chars": len(json.dumps(parsed, ensure_ascii=False)) if parsed is not None else len(final_raw),
    }


def run_delegation_batch(
    tasks: list[dict],
    specs: dict[str, SubagentSpec],
    store: ReadOnlyDataStore,
    model_fn=None,
) -> dict:
    """Chạy batch giao việc: chỉ chạy song song các task độc lập; có `depends_on` thì chạy tuần tự."""
    has_deps = any(bool(t.get("depends_on")) for t in tasks)
    mode = "sequential" if has_deps else ("parallel" if len(tasks) > 1 else "single")
    t0 = time.monotonic()

    def _run_one(task: dict) -> dict:
        spec = specs[task["subagent"]]
        res = run_subagent(spec, task["brief"], store, depth=1, model_fn=model_fn)
        res["task_id"] = task.get("id", task["subagent"])
        res["depends_on"] = task.get("depends_on") or []
        return res

    if mode == "parallel":
        with ThreadPoolExecutor(max_workers=min(len(tasks), 4)) as pool:
            results = list(pool.map(_run_one, tasks))
    else:
        results = [_run_one(t) for t in tasks]

    return {
        "mode": mode,
        "wall_ms": int((time.monotonic() - t0) * 1000),
        "results": results,
    }
