"""W01 · Prompt chaining & routing — Phân loại ticket rồi sinh test có gate checks & fallback.

Đồ thị acyclic tường minh (không có vòng lặp vô hạn):
  Input Gate (deterministic)
      -> Stage 1: Ticket Classifier (LLM, cached system prefix)
      -> Gate 1: Programmatic Classification Gate (fail-fast + citation grounding)
      -> Stage 2: Router (confidence threshold + fallback escalate route)
      -> Stage 3: Test Case Generator (LLM, route-specific prompt) [chỉ bug/feature/security]
      -> Gate 2: Programmatic Test Suite Gate (fail-fast + citation grounding)
      -> Completed (hoặc stopped_* / escalated_* / dlq_*)
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from gemini import MODEL, ModelError, call_model, extract_text, extract_usage, parse_json_object

ALLOWED_CATEGORIES = frozenset({"bug", "feature", "security", "docs", "ambiguous", "unknown"})
ALLOWED_PRIORITIES = frozenset({"P0", "P1", "P2", "P3"})
ALLOWED_TEST_TYPES = frozenset({"positive", "negative", "edge", "security", "regression", "concurrency"})
CONFIDENCE_THRESHOLD = 0.75
RUN_TIMEOUT_S = 120.0
MAX_TICKET_CHARS = 4000
MAX_STAGE_RETRIES = 3

# Thứ tự các stage (acyclic DAG cố định)
WORKFLOW_STAGES = (
    "input_gate",
    "classify",
    "gate_1_classification",
    "route",
    "generate_tests",
    "gate_2_tests",
)

# Prefix tĩnh dùng chung để tận dụng prompt caching trên nhà cung cấp LLM
SHARED_SYSTEM_PREFIX = (
    "Bạn là thành phần trong workflow sản xuất BookRoom Ticket-to-Test.\n"
    "Quy tắc bắt buộc:\n"
    "1. CHỈ trả về duy nhất một JSON object hợp lệ, không kèm lời giải thích ngoài JSON.\n"
    "2. Mọi nhận định phải bám sát nội dung ticket gốc và kèm trích dẫn nguyên văn (exact substring) "
    "từ title hoặc body của ticket.\n"
    "3. Không bịa thêm API, hành vi, hay mã lỗi không có trong ticket."
)
CACHED_PREFIX_HASH = hashlib.sha256(SHARED_SYSTEM_PREFIX.encode("utf-8")).hexdigest()[:12]

CLASSIFY_SYSTEM = (
    f"{SHARED_SYSTEM_PREFIX}\n\n"
    "Nhiệm vụ giai đoạn 1 (Phân loại ticket):\n"
    "Trả JSON đúng schema:\n"
    "{\n"
    '  "category": "bug" | "feature" | "security" | "docs" | "ambiguous" | "unknown",\n'
    '  "priority": "P0" | "P1" | "P2" | "P3",\n'
    '  "confidence": số thực từ 0.0 đến 1.0,\n'
    '  "rationale": "lý do ngắn gọn bằng tiếng Việt",\n'
    '  "citations": ["ít nhất 1 trích dẫn nguyên văn từ title hoặc body của ticket"]\n'
    "}\n"
    "Nếu ticket mơ hồ, thiếu thông tin tái hiện, hoặc không chắc nguyên nhân, "
    "hãy đặt category='ambiguous' và confidence <= 0.6."
)

ROUTE_INSTRUCTIONS: dict[str, str] = {
    "generate_bug_regression_tests": (
        "Sinh bộ test hồi quy cho lỗi (regression tests), gồm ít nhất 1 ca tái hiện đúng lỗi gốc "
        "và 1 ca kiểm chứng trạng thái mong đợi hoặc ca biên."
    ),
    "generate_feature_acceptance_tests": (
        "Sinh bộ test nghiệm thu (acceptance tests) bám sát yêu cầu mới, gồm ít nhất 1 ca positive "
        "và 1 ca edge/negative."
    ),
    "generate_security_tests": (
        "Sinh bộ test bảo mật (security tests), BẮT BUỘC có ít nhất 1 ca type='security' hoặc "
        "'negative' kiểm tra từ chối truy cập trái phép (403/401)."
    ),
}


def build_generator_system(route: str) -> str:
    specific = ROUTE_INSTRUCTIONS[route]
    return (
        f"{SHARED_SYSTEM_PREFIX}\n\n"
        f"Nhiệm vụ giai đoạn 3 (Sinh test cho tuyến `{route}`):\n"
        f"{specific}\n"
        "Trả JSON đúng schema:\n"
        "{\n"
        '  "test_suite_name": "tên ngắn gọn",\n'
        '  "route": "' + route + '",\n'
        '  "tests": [\n'
        "    {\n"
        '      "id": "TC-01",\n'
        '      "title": "tên ca test",\n'
        '      "type": "positive" | "negative" | "edge" | "security" | "regression" | "concurrency",\n'
        '      "preconditions": "điều kiện ban đầu",\n'
        '      "steps": ["bước 1", "bước 2"],\n'
        '      "expected": "kết quả mong đợi",\n'
        '      "citations": ["một đoạn ngắn nguyên văn liền kề từ title hoặc body ticket"]\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "Lưu ý: mỗi phần tử trong `citations` phải là MỘT đoạn nguyên văn liền kề, "
        "tuyệt đối KHÔNG ghép 2 câu không liền nhau.\n"
        "Sinh 2 đến 4 ca test cô đọng, thực thi được ngay."
    )


NO_USAGE = {"input_tokens": 0, "output_tokens": 0, "cached_tokens": 0, "total_tokens": 0}


@dataclass
class StageTrace:
    stage: str
    status: str
    duration_s: float
    reason: str = ""
    attempts: int = 1
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    total_tokens: int = 0
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "status": self.status,
            "duration_s": round(self.duration_s, 3),
            "reason": self.reason,
            "attempts": self.attempts,
            "tokens": {
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "cached_tokens": self.cached_tokens,
                "total_tokens": self.total_tokens,
            },
            "detail": self.detail,
        }


def _ticket_source_text(ticket: dict[str, Any]) -> str:
    return f"{ticket.get('title', '')}\n{ticket.get('body', '')}"


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def _is_grounded_quote(quote: str, source_text: str) -> bool:
    q = _norm(quote)
    return len(q) >= 8 and q in _norm(source_text)


# ---------------------------------------------------------------------------
# Gate 0: Kiểm tra input ticket xác định (fail-fast)
# ---------------------------------------------------------------------------
def validate_input_ticket(ticket: Any) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(ticket, dict):
        return False, ["ticket phải là JSON object"]
    for req in ("id", "title", "body"):
        val = ticket.get(req)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"thiếu hoặc rỗng trường bắt buộc '{req}'")
    if isinstance(ticket.get("body"), str) and len(ticket["body"]) > MAX_TICKET_CHARS:
        errors.append(f"body vượt giới hạn {MAX_TICKET_CHARS} ký tự")
    return len(errors) == 0, errors


# ---------------------------------------------------------------------------
# Gate 1: Kiểm tra output phân loại xác định (fail-fast + hallucination guard)
# ---------------------------------------------------------------------------
def validate_classification(data: Any, ticket: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return False, ["output phân loại không phải JSON object"]

    category = data.get("category")
    # Kiểm tra kiểu trước: list/dict không hash được sẽ làm phép `in` văng TypeError.
    if not isinstance(category, str) or category not in ALLOWED_CATEGORIES:
        errors.append(f"category không hợp lệ: {category!r} (cho phép: {sorted(ALLOWED_CATEGORIES)})")

    priority = data.get("priority")
    if not isinstance(priority, str) or priority not in ALLOWED_PRIORITIES:
        errors.append(f"priority không hợp lệ: {priority!r} (cho phép: {sorted(ALLOWED_PRIORITIES)})")

    confidence = data.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        errors.append(f"confidence phải là số trong [0, 1], nhận: {confidence!r}")
    elif not (0.0 <= float(confidence) <= 1.0):
        errors.append(f"confidence ngoài phạm vi [0, 1]: {confidence}")

    rationale = data.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        errors.append("thiếu rationale")

    citations = data.get("citations")
    source_text = _ticket_source_text(ticket)
    if not isinstance(citations, list) or not citations:
        errors.append("thiếu citations (hallucination guard yêu cầu ít nhất 1 trích dẫn gốc)")
    else:
        for i, c in enumerate(citations):
            if not isinstance(c, str) or not _is_grounded_quote(c, source_text):
                errors.append(f"citations[{i}] không khớp nguyên văn với ticket: {c!r}")

    return len(errors) == 0, errors


# ---------------------------------------------------------------------------
# Stage 2: Router xác định (confidence threshold + fallback escalate route)
# ---------------------------------------------------------------------------
def route_ticket(classification: dict[str, Any], threshold: float = CONFIDENCE_THRESHOLD) -> dict[str, Any]:
    category = classification["category"]
    confidence = float(classification["confidence"])

    if category in {"ambiguous", "unknown"}:
        return {
            "route": "escalate_human",
            "needs_generator": False,
            "reason": f"Phân loại '{category}' cần người triage xác nhận trước khi sinh test.",
            "confidence": confidence,
            "threshold": threshold,
        }
    if confidence < threshold:
        return {
            "route": "escalate_human",
            "needs_generator": False,
            "reason": f"Độ tin cậy {confidence:.2f} thấp hơn ngưỡng {threshold:.2f} — chuyển nhánh dự phòng.",
            "confidence": confidence,
            "threshold": threshold,
        }
    if category == "docs":
        return {
            "route": "escalate_docs_queue",
            "needs_generator": False,
            "reason": "Ticket tài liệu không thay đổi code — chuyển thẳng hàng đợi tài liệu.",
            "confidence": confidence,
            "threshold": threshold,
        }
    route_map = {
        "bug": "generate_bug_regression_tests",
        "feature": "generate_feature_acceptance_tests",
        "security": "generate_security_tests",
    }
    return {
        "route": route_map[category],
        "needs_generator": True,
        "reason": f"Đủ ngưỡng tin cậy ({confidence:.2f} >= {threshold:.2f}) — chuyển nhánh {route_map[category]}.",
        "confidence": confidence,
        "threshold": threshold,
    }


# ---------------------------------------------------------------------------
# Gate 2: Kiểm tra bộ test sinh ra xác định (fail-fast + hallucination guard)
# ---------------------------------------------------------------------------
def validate_test_suite(data: Any, route: str, ticket: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return False, ["output test suite không phải JSON object"]
    if not isinstance(data.get("test_suite_name"), str) or not data["test_suite_name"].strip():
        errors.append("thiếu test_suite_name")
    if data.get("route") != route:
        errors.append(f"route trả về {data.get('route')!r} không khớp tuyến đã định tuyến {route!r}")

    tests = data.get("tests")
    if not isinstance(tests, list) or len(tests) < 2:
        errors.append("tests phải là danh sách có ít nhất 2 ca kiểm thử")
        return False, errors

    source_text = _ticket_source_text(ticket)
    seen_ids: set[str] = set()
    has_security_or_negative = False
    for idx, tc in enumerate(tests):
        if not isinstance(tc, dict):
            errors.append(f"tests[{idx}] không phải object")
            continue
        tc_id = tc.get("id")
        if not isinstance(tc_id, str) or not tc_id.strip():
            errors.append(f"tests[{idx}] thiếu id")
        elif tc_id in seen_ids:
            errors.append(f"tests[{idx}] trùng id {tc_id!r}")
        else:
            seen_ids.add(tc_id)

        for field_name in ("title", "expected"):
            val = tc.get(field_name)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"tests[{idx}] thiếu '{field_name}'")

        tc_type = tc.get("type")
        if not isinstance(tc_type, str) or tc_type not in ALLOWED_TEST_TYPES:
            errors.append(f"tests[{idx}] type không hợp lệ: {tc_type!r}")
        elif tc_type in {"security", "negative"}:
            has_security_or_negative = True

        steps = tc.get("steps")
        if not isinstance(steps, list) or not steps or not all(isinstance(s, str) and s.strip() for s in steps):
            errors.append(f"tests[{idx}] thiếu steps hợp lệ")

        citations = tc.get("citations")
        if not isinstance(citations, list) or not citations:
            errors.append(f"tests[{idx}] thiếu citations (yêu cầu ít nhất 1 đoạn trích nguyên văn)")
        else:
            for j, c in enumerate(citations):
                if not isinstance(c, str) or not _is_grounded_quote(c, source_text):
                    errors.append(f"tests[{idx}].citations[{j}] không khớp nguyên văn ticket: {c!r}")

    if route == "generate_security_tests" and not has_security_or_negative:
        errors.append("tuyến security bắt buộc có ít nhất 1 ca type='security' hoặc 'negative'")

    return len(errors) == 0, errors


def _default_llm_call(
    system: str,
    prompt: str,
    output_tokens: int,
    *,
    timeout_s: float | None = None,
) -> dict[str, Any]:
    # Tổng ngân sách của lượt gọi (gồm cả retry + backoff) = thời gian còn lại của toàn workflow.
    effective_timeout = RUN_TIMEOUT_S if timeout_s is None else max(0.1, timeout_s)
    return call_model(
        system=system,
        prompt=prompt,
        output_tokens=output_tokens,
        timeout=effective_timeout,
        max_retries=MAX_STAGE_RETRIES,
    )


def compute_remaining_timeout(run_start: float, run_timeout_s: float) -> float:
    """Tính thời gian còn lại trước hạn chót toàn lượt (end-to-end deadline)."""
    return run_timeout_s - (time.monotonic() - run_start)


def append_dlq(entry: dict[str, Any], path: Any) -> None:
    """Ghi nối thêm một bản ghi lỗi vào file DLQ JSONL (không ghi đè bản ghi cũ)."""
    from pathlib import Path

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _format_ticket_prompt(ticket: dict[str, Any]) -> str:
    return (
        f"Ticket ID: {ticket['id']}\n"
        f"Title: {ticket['title']}\n"
        f"Body: {ticket['body']}"
    )


def _build_dlq_entry(
    trace_id: str,
    ticket: dict[str, Any] | Any,
    failed_stage: str,
    stop_reason: str,
    errors: list[str],
) -> dict[str, Any]:
    ticket_id = ticket.get("id") if isinstance(ticket, dict) else "unknown"
    return {
        "trace_id": trace_id,
        "ticket_id": ticket_id,
        "failed_stage": failed_stage,
        "stop_reason": stop_reason,
        "errors": errors,
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _total_tokens(traces: list[StageTrace]) -> dict[str, int]:
    return {
        "input_tokens": sum(t.input_tokens for t in traces),
        "output_tokens": sum(t.output_tokens for t in traces),
        "cached_tokens": sum(t.cached_tokens for t in traces),
        "total_tokens": sum(t.total_tokens for t in traces),
    }


def run_workflow(
    ticket: Any,
    *,
    llm_call: Callable[[str, str, int], dict[str, Any]] | None = None,
    confidence_threshold: float = CONFIDENCE_THRESHOLD,
    run_timeout_s: float = RUN_TIMEOUT_S,
    model_name: str = MODEL,
    scenario_label: str = "live",
) -> dict[str, Any]:
    """Chạy workflow Ticket -> Classify -> Gate 1 -> Route -> Generate Tests -> Gate 2."""
    caller = llm_call or _default_llm_call
    trace_id = f"wf-{uuid.uuid4().hex[:10]}"
    run_start = time.monotonic()
    traces: list[StageTrace] = []
    stage_calls: list[str] = []

    def _finish(
        status: str,
        *,
        classification: dict[str, Any] | None = None,
        routing: dict[str, Any] | None = None,
        test_suite: dict[str, Any] | None = None,
        dlq_entry: dict[str, Any] | None = None,
        errors: list[str] | None = None,
    ) -> dict[str, Any]:
        return {
            "trace_id": trace_id,
            "scenario": scenario_label,
            "ticket_id": ticket.get("id") if isinstance(ticket, dict) else "unknown",
            "ticket_title": ticket.get("title") if isinstance(ticket, dict) else "",
            "model": model_name,
            "cached_prefix_hash": CACHED_PREFIX_HASH,
            "cached_prefix_chars": len(SHARED_SYSTEM_PREFIX),
            "status": status,
            "stage_calls": stage_calls,
            "total_duration_s": round(time.monotonic() - run_start, 3),
            "tokens": _total_tokens(traces),
            "classification": classification,
            "routing": routing,
            "test_suite": test_suite,
            "dlq_entry": dlq_entry,
            "errors": errors or [],
            "traces": [t.to_dict() for t in traces],
        }

    def _timed_out() -> bool:
        return compute_remaining_timeout(run_start, run_timeout_s) <= 0.0

    def _invoke(system: str, prompt: str, output_tokens: int) -> dict[str, Any]:
        remaining = compute_remaining_timeout(run_start, run_timeout_s)
        if llm_call is None:
            return _default_llm_call(system, prompt, output_tokens, timeout_s=remaining)
        return caller(system, prompt, output_tokens)

    # --- Gate 0: Input validation ---
    t0 = time.monotonic()
    ok_in, in_errors = validate_input_ticket(ticket)
    traces.append(
        StageTrace(
            stage="input_gate",
            status="pass" if ok_in else "fail",
            duration_s=time.monotonic() - t0,
            reason="Đủ trường bắt buộc" if ok_in else "; ".join(in_errors),
            detail={"errors": in_errors},
        )
    )
    if not ok_in:
        dlq = _build_dlq_entry(trace_id, ticket, "input_gate", "stopped_input_gate", in_errors)
        return _finish("stopped_input_gate", dlq_entry=dlq, errors=in_errors)

    ticket_prompt = _format_ticket_prompt(ticket)

    # --- Stage 1: Classify ---
    if _timed_out():
        dlq = _build_dlq_entry(trace_id, ticket, "classify", "stopped_timeout", ["vượt RUN_TIMEOUT_S"])
        return _finish("stopped_timeout", dlq_entry=dlq, errors=["vượt RUN_TIMEOUT_S"])

    t0 = time.monotonic()
    usage = dict(NO_USAGE)
    stage_calls.append("classify")
    try:
        raw_cls_resp = _invoke(CLASSIFY_SYSTEM, ticket_prompt, 500)
        usage = extract_usage(raw_cls_resp)
        raw_cls_text = extract_text(raw_cls_resp)
        classification = parse_json_object(raw_cls_text)
        traces.append(
            StageTrace(
                stage="classify",
                status="ok",
                duration_s=time.monotonic() - t0,
                attempts=int(raw_cls_resp.get("_attempts", 1)),
                reason="Đã phân loại ticket",
                input_tokens=usage["input_tokens"],
                output_tokens=usage["output_tokens"],
                cached_tokens=usage["cached_tokens"],
                total_tokens=usage["total_tokens"],
                detail={"raw_output": classification},
            )
        )
    except ModelError as e:
        stop = "dlq_retry_exhausted" if e.transient else "stopped_model_error"
        traces.append(
            StageTrace(stage="classify", status="error", duration_s=time.monotonic() - t0, reason=str(e))
        )
        dlq = _build_dlq_entry(trace_id, ticket, "classify", stop, [str(e)])
        return _finish(stop, dlq_entry=dlq, errors=[str(e)])
    except (ValueError, json.JSONDecodeError) as e:
        err = [f"JSON phân loại không hợp lệ: {e}"]
        traces.append(
            StageTrace(stage="classify", status="fail", duration_s=time.monotonic() - t0, reason=err[0], **usage)
        )
        dlq = _build_dlq_entry(trace_id, ticket, "gate_1_classification", "stopped_gate_1", err)
        return _finish("stopped_gate_1", dlq_entry=dlq, errors=err)

    # --- Gate 1: Programmatic Classification Gate (FAIL FAST!) ---
    t0 = time.monotonic()
    ok_g1, g1_errors = validate_classification(classification, ticket)
    traces.append(
        StageTrace(
            stage="gate_1_classification",
            status="pass" if ok_g1 else "fail",
            duration_s=time.monotonic() - t0,
            reason="Output phân loại hợp lệ và có trích dẫn gốc" if ok_g1 else "; ".join(g1_errors),
            detail={"errors": g1_errors},
        )
    )
    if not ok_g1:
        dlq = _build_dlq_entry(trace_id, ticket, "gate_1_classification", "stopped_gate_1", g1_errors)
        return _finish("stopped_gate_1", classification=classification, dlq_entry=dlq, errors=g1_errors)

    # --- Stage 2: Router ---
    t0 = time.monotonic()
    routing = route_ticket(classification, threshold=confidence_threshold)
    traces.append(
        StageTrace(
            stage="route",
            status="ok",
            duration_s=time.monotonic() - t0,
            reason=routing["reason"],
            detail=routing,
        )
    )

    if routing["route"] == "escalate_human":
        return _finish("escalated_low_confidence", classification=classification, routing=routing)
    if routing["route"] == "escalate_docs_queue":
        return _finish("escalated_docs_queue", classification=classification, routing=routing)

    # --- Stage 3: Test Case Generator ---
    if _timed_out():
        dlq = _build_dlq_entry(trace_id, ticket, "generate_tests", "stopped_timeout", ["vượt RUN_TIMEOUT_S"])
        return _finish(
            "stopped_timeout",
            classification=classification,
            routing=routing,
            dlq_entry=dlq,
            errors=["vượt RUN_TIMEOUT_S"],
        )

    t0 = time.monotonic()
    usage = dict(NO_USAGE)
    stage_calls.append("generate_tests")
    gen_system = build_generator_system(routing["route"])
    gen_prompt = (
        f"{ticket_prompt}\n\n"
        f"Kết quả phân loại đã qua Gate 1:\n"
        f"{json.dumps(classification, ensure_ascii=False)}"
    )
    try:
        raw_gen_resp = _invoke(gen_system, gen_prompt, 1200)
        usage = extract_usage(raw_gen_resp)
        raw_gen_text = extract_text(raw_gen_resp)
        test_suite = parse_json_object(raw_gen_text)
        raw_tests = test_suite.get("tests")
        traces.append(
            StageTrace(
                stage="generate_tests",
                status="ok",
                duration_s=time.monotonic() - t0,
                attempts=int(raw_gen_resp.get("_attempts", 1)),
                reason=f"Đã sinh {len(raw_tests) if isinstance(raw_tests, list) else 0} ca test",
                input_tokens=usage["input_tokens"],
                output_tokens=usage["output_tokens"],
                cached_tokens=usage["cached_tokens"],
                total_tokens=usage["total_tokens"],
            )
        )
    except ModelError as e:
        stop = "dlq_retry_exhausted" if e.transient else "stopped_model_error"
        traces.append(
            StageTrace(stage="generate_tests", status="error", duration_s=time.monotonic() - t0, reason=str(e))
        )
        dlq = _build_dlq_entry(trace_id, ticket, "generate_tests", stop, [str(e)])
        return _finish(stop, classification=classification, routing=routing, dlq_entry=dlq, errors=[str(e)])
    except (ValueError, json.JSONDecodeError) as e:
        err = [f"JSON test suite không hợp lệ: {e}"]
        traces.append(
            StageTrace(stage="generate_tests", status="fail", duration_s=time.monotonic() - t0, reason=err[0], **usage)
        )
        dlq = _build_dlq_entry(trace_id, ticket, "gate_2_tests", "stopped_gate_2", err)
        return _finish(
            "stopped_gate_2",
            classification=classification,
            routing=routing,
            dlq_entry=dlq,
            errors=err,
        )

    # --- Gate 2: Programmatic Test Suite Gate ---
    t0 = time.monotonic()
    ok_g2, g2_errors = validate_test_suite(test_suite, routing["route"], ticket)
    traces.append(
        StageTrace(
            stage="gate_2_tests",
            status="pass" if ok_g2 else "fail",
            duration_s=time.monotonic() - t0,
            reason="Bộ test hợp lệ và có trích dẫn gốc" if ok_g2 else "; ".join(g2_errors),
            detail={"errors": g2_errors},
        )
    )
    if not ok_g2:
        dlq = _build_dlq_entry(trace_id, ticket, "gate_2_tests", "stopped_gate_2", g2_errors)
        return _finish(
            "stopped_gate_2",
            classification=classification,
            routing=routing,
            test_suite=test_suite,
            dlq_entry=dlq,
            errors=g2_errors,
        )

    return _finish("completed", classification=classification, routing=routing, test_suite=test_suite)
