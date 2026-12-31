"""Orchestrator-Workers có giới hạn cứng cho bài O01.

Thiết kế:
1. Planner lập kế hoạch phân việc động (DelegationPlan).
2. Validator cưỡng chế giới hạn cứng:
   - MAX_WORKERS = 3 (chặn fan-out quá mức, tự động cắt/ghi log nếu planner đề xuất > 3)
   - ALLOWED_SUBSYSTEMS = ("auth", "payments", "database", "gateway") (cấm tự gọi "orchestrator")
   - Không trùng lặp subsystem trong cùng một lượt
3. Executor chạy song song có giới hạn MAX_CONCURRENCY = 2, mỗi worker có ngữ cảnh cô lập
   (chỉ nhận JSON của đúng subsystem được giao), timeout riêng và bắt lỗi để graceful degradation.
4. Synthesizer chỉ dùng claim từ các worker thành công, gắn source_worker + evidence_ref,
   và liệt kê tường minh failed_subtasks nếu có worker lỗi/timeout.
5. Deterministic grounding verifier kiểm tra mọi source_worker và evidence_ref có thật trong log.
"""
from __future__ import annotations

import concurrent.futures
import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from gemini import call_model, extract_text, extract_usage, parse_json_object
from router import ALLOWED_SUBSYSTEMS, SUBSYSTEM_DIR, WORKER_SYSTEM, load_subsystem_data, rule_route

MAX_WORKERS = 3
MAX_CONCURRENCY = 2
WORKER_TIMEOUT_S = 60.0
WORKER_MAX_STEPS = 3
MULTI_SUBSYSTEM_HINTS = ("504", "502", "pending", "chậm", "chập chờn", "toàn bộ", "sau deploy", "sau bản deploy", "chưa rõ")

PLANNER_SYSTEM = f"""Bạn là điều phối viên (orchestrator) phân loại sự cố trên nhiều hệ thống con.
Các hệ thống con được phép giao worker (TUYỆT ĐỐI KHÔNG tự gọi "orchestrator"):
- auth: đăng nhập, SSO, SAML, 401, session, token
- payments: checkout, thanh toán, billing, Stripe webhook, duplicate charge, pending order
- database: Postgres, lock, connection pool, migration, slow query, replica
- gateway: HTTP 502, 504, timeout biên, circuit breaker

Giới hạn cứng: tối đa {MAX_WORKERS} worker. Chỉ chọn "orchestrate" khi sự cố liên quan nhiều hệ thống hoặc mơ hồ chưa rõ nguồn gốc.
Trả về JSON duy nhất:
{{
  "mode": "single_route | orchestrate",
  "justification": "lý do chọn mode này",
  "subtasks": [
    {{
      "subsystem": "auth | payments | database | gateway",
      "focus": "câu hỏi điều tra cụ thể cho worker này"
    }}
  ]
}}
"""

SYNTH_SYSTEM = """Bạn là điều phối viên tổng hợp kết quả từ các worker.
Quy tắc BẮT BUỘC:
- CHỈ được dùng thông tin có trong worker_results thành công. KHÔNG bịa nguyên nhân hay mã event ngoài output của worker.
- Mọi claim phải gắn đúng source_worker và evidence_ref có thật trong output của worker đó.
- Nếu có failed_subtasks, phải ghi rõ tên hệ thống con chưa kiểm tra được.

Trả về JSON duy nhất:
{
  "root_cause": "kết luận nguyên nhân gốc ngắn gọn (2-3 câu)",
  "impacted_subsystems": ["tên subsystem thực sự lỗi"],
  "claims": [
    {"claim": "một ý cụ thể", "source_worker": "worker_id", "evidence_ref": "MÃ_EVENT"}
  ],
  "recommended_actions": ["bước xử lý 1", "bước xử lý 2"]
}
"""


@dataclass(frozen=True)
class Limits:
    max_workers: int = MAX_WORKERS
    max_concurrency: int = MAX_CONCURRENCY
    worker_timeout_s: float = WORKER_TIMEOUT_S
    worker_max_steps: int = WORKER_MAX_STEPS


def validate_plan(raw_plan: dict, limits: Limits = Limits()) -> tuple[dict, list[str]]:
    """Cưỡng chế giới hạn cứng cho DelegationPlan."""
    notes: list[str] = []
    raw_subtasks = raw_plan.get("subtasks") or []
    if not isinstance(raw_subtasks, list):
        raise ValueError("subtasks phải là list")

    cleaned: list[dict] = []
    seen_subs: set[str] = set()
    for idx, item in enumerate(raw_subtasks, start=1):
        if not isinstance(item, dict):
            notes.append(f"Bỏ qua subtask #{idx}: không phải dict")
            continue
        sub = str(item.get("subsystem") or "").strip().lower()
        focus = str(item.get("focus") or "").strip()
        if sub == "orchestrator":
            notes.append("Từ chối subtask tự gọi 'orchestrator' (chặn đệ quy)")
            continue
        if sub not in ALLOWED_SUBSYSTEMS:
            notes.append(f"Từ chối subsystem không hợp lệ: '{sub}'")
            continue
        if sub in seen_subs:
            notes.append(f"Bỏ qua subsystem trùng lặp: '{sub}'")
            continue
        if len(cleaned) >= limits.max_workers:
            notes.append(f"Cắt subtask '{sub}' vì vượt giới hạn cứng MAX_WORKERS={limits.max_workers}")
            continue
        seen_subs.add(sub)
        cleaned.append(
            {
                "worker_id": f"w{len(cleaned) + 1}-{sub}",
                "subsystem": sub,
                "focus": focus or f"Kiểm tra lỗi và tác động liên quan trên {sub}",
            }
        )

    if not cleaned:
        raise ValueError("Kế hoạch không còn subtask hợp lệ nào sau khi kiểm tra giới hạn")

    mode = str(raw_plan.get("mode") or ("orchestrate" if len(cleaned) > 1 else "single_route")).strip()
    if mode not in ("single_route", "orchestrate"):
        mode = "orchestrate" if len(cleaned) > 1 else "single_route"

    return {
        "mode": mode,
        "justification": str(raw_plan.get("justification") or "").strip(),
        "subtasks": cleaned,
    }, notes


def _run_one_worker(
    subtask: dict,
    incident: dict,
    model_fn: Callable[..., dict],
    data_dir: Path,
    timeout_s: float,
    max_steps: int,
) -> dict:
    """Chạy 1 worker trong ngữ cảnh cô lập (chỉ thấy dữ liệu của đúng subsystem)."""
    sub = subtask["subsystem"]
    worker_id = subtask["worker_id"]
    t0 = time.monotonic()
    try:
        sub_data = load_subsystem_data(sub, data_dir=data_dir)
        valid_event_ids = {ev["id"] for ev in sub_data.get("events", []) if "id" in ev}
        prompt = (
            f"Sự cố {incident['id']}: {incident['title']}\n"
            f"Mô tả sự cố: {incident['description']}\n"
            f"Nhiệm vụ riêng của bạn ({worker_id}): {subtask['focus']}\n"
            f"Giới hạn bước: {max_steps}\n"
            f"Dữ liệu CHỈ của hệ thống {sub}:\n{json.dumps(sub_data, ensure_ascii=False, indent=2)}"
        )
        resp = model_fn(WORKER_SYSTEM, prompt, output_tokens=600, timeout=timeout_s)
        usage = extract_usage(resp)
        parsed = parse_json_object(extract_text(resp))
        findings = []
        for f in parsed.get("findings") or []:
            if isinstance(f, dict):
                ref = str(f.get("evidence_ref") or "").strip()
                if ref and ref in valid_event_ids:
                    findings.append({"claim": str(f.get("claim") or "").strip(), "evidence_ref": ref})
        return {
            "worker_id": worker_id,
            "subsystem": sub,
            "focus": subtask["focus"],
            "status": "ok",
            "steps_used": 1,
            "severity": str(parsed.get("severity") or "unknown"),
            "summary": str(parsed.get("summary") or "").strip(),
            "findings": findings,
            "valid_event_ids": sorted(valid_event_ids),
            "tokens": usage["total_tokens"],
            "latency_s": round(time.monotonic() - t0, 2),
            "error": None,
        }
    except Exception as exc:  # noqa: BLE001 - graceful degradation per worker
        return {
            "worker_id": worker_id,
            "subsystem": sub,
            "focus": subtask["focus"],
            "status": "failed",
            "steps_used": 1,
            "severity": "unknown",
            "summary": "",
            "findings": [],
            "valid_event_ids": [],
            "tokens": 0,
            "latency_s": round(time.monotonic() - t0, 2),
            "error": f"{type(exc).__name__}: {str(exc)[:200]}",
        }


def verify_synthesis_grounding(synthesis: dict, worker_results: list[dict]) -> dict:
    """Chấm xác định: mọi claim phải gắn worker thành công và evidence_ref có thật."""
    ok_workers: dict[str, set[str]] = {}
    for w in worker_results:
        if w.get("status") == "ok":
            refs = {str(f.get("evidence_ref") or "").strip() for f in w.get("findings") or [] if f.get("evidence_ref")}
            ok_workers[w["worker_id"]] = refs

    claims = synthesis.get("claims") or []
    bad_claims: list[dict] = []
    for c in claims:
        sw = str(c.get("source_worker") or "").strip()
        ref = str(c.get("evidence_ref") or "").strip()
        if sw not in ok_workers:
            bad_claims.append({"claim": c, "reason": f"source_worker '{sw}' không tồn tại hoặc đã lỗi"})
        elif ref not in ok_workers[sw]:
            bad_claims.append({"claim": c, "reason": f"evidence_ref '{ref}' không có trong output của {sw}"})

    return {
        "grounding_ok": len(bad_claims) == 0 and len(claims) > 0,
        "claim_count": len(claims),
        "bad_claims": bad_claims,
    }


def should_use_direct_route(incident: dict) -> tuple[bool, dict]:
    """Cổng hybrid: dùng rule_route trước khi gọi orchestrator planner để tránh over-orchestration."""
    decision = rule_route(incident)
    text = f"{incident.get('title', '')} {incident.get('description', '')}".lower()
    has_cross_hint = any(h in text for h in MULTI_SUBSYSTEM_HINTS)
    if decision["confidence"] >= 0.85 and not has_cross_hint:
        return True, decision
    return False, decision


def run_orchestrator(
    incident: dict,
    model_fn: Callable[..., dict] | None = None,
    worker_runner: Callable[[dict, dict, Path, float, int], dict] | None = None,
    planner_fn: Callable[[dict], dict] | None = None,
    synth_fn: Callable[[dict, list[dict], list[dict]], dict] | None = None,
    limits: Limits = Limits(),
    data_dir: Path = SUBSYSTEM_DIR,
    use_router_gate: bool = True,
) -> dict:
    """Chạy orchestrator-workers với cổng hybrid, giới hạn cứng và tổng hợp có truy vết bằng chứng."""
    t0 = time.monotonic()
    llm = model_fn or call_model
    planner_tokens = 0
    synth_tokens = 0
    gate_used = False

    # 1. Cổng hybrid (chỉ bỏ qua khi test truyền planner_fn riêng hoặc tắt use_router_gate)
    if use_router_gate and planner_fn is None:
        direct, gate_decision = should_use_direct_route(incident)
        if direct:
            gate_used = True
            raw_plan = {
                "mode": "single_route",
                "justification": (
                    f"Cổng hybrid chọn single_route tới '{gate_decision['subsystem']}' "
                    f"(confidence={gate_decision['confidence']}, không có dấu hiệu đa hệ thống)."
                ),
                "subtasks": [
                    {
                        "subsystem": gate_decision["subsystem"],
                        "focus": f"Điều tra trực tiếp sự cố {incident['id']} trên {gate_decision['subsystem']}",
                    }
                ],
            }
        else:
            raw_plan = None
    else:
        raw_plan = None

    # 2. Plan
    if raw_plan is not None:
        pass
    elif planner_fn is not None:
        raw_plan = planner_fn(incident)
    else:
        p_prompt = (
            f"Sự cố {incident['id']}: {incident['title']}\n"
            f"Mô tả: {incident['description']}\n"
            "Hãy quyết định mode và danh sách subtask cần điều tra."
        )
        p_resp = llm(PLANNER_SYSTEM, p_prompt, output_tokens=500)
        planner_tokens = extract_usage(p_resp)["total_tokens"]
        raw_plan = parse_json_object(extract_text(p_resp))

    plan, guard_notes = validate_plan(raw_plan, limits=limits)

    # 2. Fan-out song song có giới hạn MAX_CONCURRENCY
    active_lock = threading.Lock()
    active_now = 0
    peak_concurrency = 0

    def _wrapped_run(st: dict) -> dict:
        nonlocal active_now, peak_concurrency
        with active_lock:
            active_now += 1
            peak_concurrency = max(peak_concurrency, active_now)
        try:
            if worker_runner is not None:
                return worker_runner(st, incident, data_dir, limits.worker_timeout_s, limits.worker_max_steps)
            return _run_one_worker(st, incident, llm, data_dir, limits.worker_timeout_s, limits.worker_max_steps)
        finally:
            with active_lock:
                active_now -= 1

    worker_results: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=limits.max_concurrency) as pool:
        future_map = {pool.submit(_wrapped_run, st): st for st in plan["subtasks"]}
        for fut, st in future_map.items():
            try:
                res = fut.result(timeout=limits.worker_timeout_s + 5.0)
            except concurrent.futures.TimeoutError:
                res = {
                    "worker_id": st["worker_id"],
                    "subsystem": st["subsystem"],
                    "focus": st["focus"],
                    "status": "timeout",
                    "severity": "unknown",
                    "summary": "",
                    "findings": [],
                    "valid_event_ids": [],
                    "tokens": 0,
                    "latency_s": limits.worker_timeout_s,
                    "error": f"TimeoutError: vượt {limits.worker_timeout_s}s",
                }
            worker_results.append(res)

    # Giữ thứ tự ổn định theo kế hoạch
    order = {st["worker_id"]: i for i, st in enumerate(plan["subtasks"])}
    worker_results.sort(key=lambda w: order.get(w["worker_id"], 999))

    failed_subtasks = [
        {"worker_id": w["worker_id"], "subsystem": w["subsystem"], "status": w["status"], "error": w["error"]}
        for w in worker_results
        if w.get("status") != "ok"
    ]
    worker_tokens = sum(int(w.get("tokens") or 0) for w in worker_results)

    # 3. Synthesize
    compact_workers = [
        {
            "worker_id": w["worker_id"],
            "subsystem": w["subsystem"],
            "status": w["status"],
            "severity": w["severity"],
            "summary": w["summary"],
            "findings": w["findings"],
        }
        for w in worker_results
        if w.get("status") == "ok"
    ]
    if synth_fn is not None:
        synthesis = synth_fn(incident, compact_workers, failed_subtasks)
    else:
        s_prompt = (
            f"Sự cố {incident['id']}: {incident['title']}\n"
            f"Mô tả: {incident['description']}\n"
            f"worker_results (đã thành công):\n{json.dumps(compact_workers, ensure_ascii=False, indent=2)}\n"
            f"failed_subtasks:\n{json.dumps(failed_subtasks, ensure_ascii=False, indent=2)}"
        )
        s_resp = llm(SYNTH_SYSTEM, s_prompt, output_tokens=900)
        synth_tokens = extract_usage(s_resp)["total_tokens"]
        synthesis = parse_json_object(extract_text(s_resp))

    synthesis["failed_subtasks"] = failed_subtasks
    grounding = verify_synthesis_grounding(synthesis, worker_results)
    elapsed = round(time.monotonic() - t0, 2)

    all_evidence_ids = sorted(
        {
            str(f.get("evidence_ref") or "").strip()
            for w in worker_results
            if w.get("status") == "ok"
            for f in w.get("findings") or []
            if f.get("evidence_ref")
        }
    )
    return {
        "incident_id": incident["id"],
        "pattern": "orchestrator_workers",
        "plan": plan,
        "guard_notes": guard_notes,
        "limits": {
            "max_workers": limits.max_workers,
            "max_concurrency": limits.max_concurrency,
            "worker_timeout_s": limits.worker_timeout_s,
            "worker_max_steps": limits.worker_max_steps,
        },
        "peak_concurrency": peak_concurrency,
        "investigated_subsystems": [w["subsystem"] for w in worker_results],
        "workers_spawned": len(worker_results),
        "worker_results": worker_results,
        "synthesis": synthesis,
        "grounding": grounding,
        "evidence_ids": all_evidence_ids,
        "tokens": {
            "planner": planner_tokens,
            "workers": worker_tokens,
            "synthesizer": synth_tokens,
            "total": planner_tokens + worker_tokens + synth_tokens,
        },
        "latency_s": elapsed,
    }
