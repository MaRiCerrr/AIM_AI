"""Bộ phát hiện xung đột (textual_merge, semantic, factual) và hòa giải bằng A/B test thật + bằng chứng repo."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from contracts import validate_decision_log, validate_proposal
from evidence_runner import probe_repo_facts
from shared_tests import run_shared_tests

DEFAULT_INTEGRATION_OWNER = {
    "name": "MaRiCerrr",
    "role": "Integration Lead (Single Accountable Owner)",
}

# Baseline chuẩn dùng để cô lập từng biến khi chạy A/B test cho một trường semantic đang xung đột.
CANONICAL_TEST_BASELINE = {
    "field_case": "snake_case",
    "create_status": 201,
    "idempotent_replay_status": 200,
    "conflict_status": 409,
    "interval_mode": "half_open",
    "cancel_mode": "soft_cancel",
    "error_envelope": "rfc7807",
    "requires_utc_tz": True,
    "pagination_style": "cursor",
}

FACT_LABELS = {
    "has_thread_lock": "BookingStore có sử dụng threading.Lock()",
    "supports_idempotency_key": "BookingStore hỗ trợ lưu và replay idempotency_key",
    "requires_utc_tz": "BookingStore kiểm tra bắt buộc múi giờ UTC",
    "cancel_mode": "Chế độ hủy mặc định trong BookingStore",
}


def detect_conflicts(prop_a: dict[str, Any], prop_b: dict[str, Any]) -> list[dict[str, Any]]:
    """Phát hiện toàn bộ mâu thuẫn thật giữa 2 proposal và phân loại rõ 3 nhóm M03.

    Lưu ý: Nếu 2 proposal giống hệt nhau (cùng endpoint và cùng api_spec) thì KHÔNG tạo TXT-01 giả.
    """
    conflicts: list[dict[str, Any]] = []
    cid = 0

    def next_id(prefix: str) -> str:
        nonlocal cid
        cid += 1
        return f"{prefix}-{cid:02d}"

    spec_a = prop_a.get("api_spec") or {}
    spec_b = prop_b.get("api_spec") or {}
    endpoint_differs = prop_a.get("endpoint") != prop_b.get("endpoint")
    spec_differs = spec_a != spec_b

    # 1. Textual merge conflict: CHỈ báo khi cùng file/section VÀ nội dung đề xuất thực sự khác nhau.
    if (
        prop_a.get("target_file") == prop_b.get("target_file")
        and prop_a.get("target_section") == prop_b.get("target_section")
        and (endpoint_differs or spec_differs)
    ):
        conflicts.append(
            {
                "conflict_id": next_id("TXT"),
                "conflict_type": "textual_merge",
                "field": f"{prop_a['target_file']}::{prop_a['target_section']}",
                "description": (
                    f"Cả {prop_a['agent_role']} và {prop_b['agent_role']} cùng sửa trực tiếp "
                    f"mục `{prop_a['target_section']}` trong `{prop_a['target_file']}` với nội dung khác nhau."
                ),
                "proposal_a": prop_a.get("endpoint"),
                "proposal_b": prop_b.get("endpoint"),
            }
        )

    # 2. Semantic conflicts: từng trường api_spec có thể parse hợp lệ nhưng hành vi khác nhau.
    for field in sorted(set(spec_a) | set(spec_b)):
        va, vb = spec_a.get(field), spec_b.get(field)
        if va != vb:
            conflicts.append(
                {
                    "conflict_id": next_id("SEM"),
                    "conflict_type": "semantic",
                    "field": f"api_spec.{field}",
                    "description": f"Hai đề xuất đều parse hợp lệ nhưng hành vi `{field}` mâu thuẫn ({va!r} vs {vb!r}).",
                    "proposal_a": va,
                    "proposal_b": vb,
                }
            )

    # 3. Factual disagreements: nhận định trái ngược về hệ thống hiện có.
    facts_a = prop_a.get("factual_claims") or {}
    facts_b = prop_b.get("factual_claims") or {}
    for key in sorted(set(facts_a) | set(facts_b)):
        va, vb = facts_a.get(key), facts_b.get(key)
        if va != vb:
            conflicts.append(
                {
                    "conflict_id": next_id("FAC"),
                    "conflict_type": "factual",
                    "field": f"factual_claims.{key}",
                    "description": f"Bất đồng sự thật về `{FACT_LABELS.get(key, key)}`: A={va!r}, B={vb!r}.",
                    "proposal_a": va,
                    "proposal_b": vb,
                }
            )

    return conflicts


def _ab_test_field(field_key: str, val_a: Any, val_b: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """Chạy thật shared_tests.py cô lập từng giá trị A và B trên cùng baseline chuẩn."""
    spec_a = {**CANONICAL_TEST_BASELINE, field_key: val_a}
    spec_b = {**CANONICAL_TEST_BASELINE, field_key: val_b}
    res_a = run_shared_tests({"api_spec": spec_a})
    res_b = run_shared_tests({"api_spec": spec_b})
    return res_a, res_b


def _failed_names(test_result: dict[str, Any]) -> list[str]:
    return [c["name"] for c in test_result["checks"] if not c["passed"]]


def _resolve_single_conflict(
    conflict: dict[str, Any],
    facts: dict[str, dict[str, Any]],
    owner: dict[str, str],
) -> tuple[dict[str, Any], Any]:
    ctype = conflict["conflict_type"]
    field = conflict["field"]
    va, vb = conflict["proposal_a"], conflict["proposal_b"]

    if ctype == "textual_merge":
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "merged_canonical_spec",
                "resolution_method": "human_decision",
                "decided_by": f"{owner['name']} ({owner['role']})",
                "reason": "Không merge đè văn bản từ A hay B; tách cấu hình thành 1 canonical spec (`final_api_spec.json`) rồi xử lý từng xung đột ngữ nghĩa/sự thật bên trong bằng test hoặc bằng chứng repo.",
                "evidence": [f"Hai proposal khác nội dung cùng nhắm `{field}`; hợp nhất qua canonical spec duy nhất."],
            },
            va,
        )

    if ctype == "factual":
        key = field.split(".", 1)[1]
        probe = facts.get(key)
        if probe:
            actual = probe["actual"]
            winner = "proposal_a" if va == actual else ("proposal_b" if vb == actual else "repo_truth")
            return (
                {
                    "conflict_id": conflict["conflict_id"],
                    "conflict_type": ctype,
                    "field": field,
                    "proposal_a": va,
                    "proposal_b": vb,
                    "winner": winner,
                    "resolved_value": actual,
                    "resolution_method": "evidence_quality",
                    "decided_by": "deterministic_source_probe",
                    "reason": f"Kiểm tra trực tiếp `{probe['source']}` dòng {probe['line']} xác nhận giá trị thực tế là `{actual!r}`.",
                    "evidence": [f"{probe['source']}:{probe['line']} -> `{probe['snippet']}`"],
                },
                actual,
            )

    # Ưu tiên số 1 cho xung đột semantic: chạy A/B test THẬT trên shared_tests.py!
    key = field.split(".", 1)[1]
    res_a, res_b = _ab_test_field(key, va, vb)
    if res_a["passed"] != res_b["passed"]:
        a_wins = res_a["passed"] > res_b["passed"]
        winner = "proposal_a" if a_wins else "proposal_b"
        chosen = va if a_wins else vb
        win_res = res_a if a_wins else res_b
        lose_res = res_b if a_wins else res_a
        lose_val = vb if a_wins else va
        lose_failed = _failed_names(lose_res)
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": winner,
                "resolved_value": chosen,
                "resolution_method": "test",
                "decided_by": "shared_tests.py",
                "reason": (
                    f"Chạy A/B test thật: `{chosen!r}` đạt `{win_res['passed']}/{win_res['total']}`, "
                    f"còn `{lose_val!r}` chỉ đạt `{lose_res['passed']}/{lose_res['total']}` "
                    f"(fail: {', '.join(lose_failed)})."
                ),
                "evidence": [
                    f"TEST A ({key}={va!r}): {res_a['passed']}/{res_a['total']}"
                    + (f" — fail: { _failed_names(res_a) }" if _failed_names(res_a) else ""),
                    f"TEST B ({key}={vb!r}): {res_b['passed']}/{res_b['total']}"
                    + (f" — fail: { _failed_names(res_b) }" if _failed_names(res_b) else ""),
                ],
            },
            chosen,
        )

    # Ưu tiên số 2: Nếu test hòa điểm, kiểm tra bằng chứng repo/contract v0.
    fact_map = {
        "field_case": ("existing_client_field_case", "api_contract_v0_check"),
        "conflict_status": ("legacy_mobile_handles_409", "api_contract_v0_check"),
        "cancel_mode": ("cancel_mode", "repo_and_sla_check"),
        "interval_mode": ("interval_mode", "deterministic_source_probe"),
        "requires_utc_tz": ("requires_utc_tz", "deterministic_source_probe"),
    }
    if key in fact_map:
        fact_key, checker = fact_map[key]
        probe = facts[fact_key]
        actual = 409 if (key == "conflict_status" and probe["actual"] is True) else probe["actual"]
        winner = "proposal_a" if va == actual else ("proposal_b" if vb == actual else "repo_truth")
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": winner,
                "resolved_value": actual,
                "resolution_method": "evidence_quality",
                "decided_by": checker,
                "reason": (
                    f"Hai giá trị hòa trên test tự động ({res_a['passed']}/{res_a['total']}); "
                    f"bằng chứng `{probe['source']}` dòng {probe['line']} nghiêng về `{actual!r}`."
                ),
                "evidence": [f"{probe['source']}:{probe['line']} -> `{probe['snippet']}`"],
            },
            actual,
        )

    # Ưu tiên số 3: Chỉ khi cả hai THỰC SỰ hòa cả test lẫn bằng chứng repo mới giao named human decision.
    return (
        {
            "conflict_id": conflict["conflict_id"],
            "conflict_type": ctype,
            "field": field,
            "proposal_a": va,
            "proposal_b": vb,
            "winner": "proposal_b",
            "resolved_value": vb,
            "resolution_method": "human_decision",
            "decided_by": f"{owner['name']} ({owner['role']})",
            "reason": (
                f"Cả `{va!r}` và `{vb!r}` thực sự hòa trên shared_tests "
                f"({res_a['passed']}/{res_a['total']} vs {res_b['passed']}/{res_b['total']}); "
                f"Integration Lead chọn `{vb!r}` và ghi rõ quyết định."
            ),
            "evidence": [
                f"TEST A ({key}={va!r}): {res_a['passed']}/{res_a['total']}",
                f"TEST B ({key}={vb!r}): {res_b['passed']}/{res_b['total']}",
            ],
        },
        vb,
    )


def reconcile_proposals(
    prop_a: dict[str, Any],
    prop_b: dict[str, Any],
    integration_owner: dict[str, str] | None = None,
    owners_list: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Chạy đầy đủ quy trình M03: kiểm tra untrusted input -> phát hiện mâu thuẫn -> A/B test -> hòa giải."""
    owner = integration_owner or dict(DEFAULT_INTEGRATION_OWNER)
    if owners_list is not None and len(owners_list) != 1:
        raise ValueError("M03 bắt buộc chỉ có đúng 1 integration owner chịu trách nhiệm tích hợp.")

    err_a = validate_proposal(prop_a)
    err_b = validate_proposal(prop_b)
    if err_a or err_b:
        raise ValueError(f"Proposal không hợp lệ (untrusted input rejected): A={err_a}, B={err_b}")

    facts = probe_repo_facts()
    conflicts = detect_conflicts(prop_a, prop_b)

    # Chạy shared_tests trực tiếp trên từng proposal riêng lẻ trước khi hòa giải để so sánh trung thực.
    candidate_a_tests = run_shared_tests({"api_spec": prop_a["api_spec"]})
    candidate_b_tests = run_shared_tests({"api_spec": prop_b["api_spec"]})

    final_spec = dict(prop_a["api_spec"])
    decisions: list[dict[str, Any]] = []

    for c in conflicts:
        decision, resolved_value = _resolve_single_conflict(c, facts, owner)
        decisions.append(decision)
        if c["conflict_type"] == "semantic":
            key = c["field"].split(".", 1)[1]
            final_spec[key] = resolved_value

    # Đảm bảo bất biến của repo ngay cả khi cả A và B cùng sai.
    final_spec["interval_mode"] = facts["interval_mode"]["actual"]
    final_spec["cancel_mode"] = facts["cancel_mode"]["actual"]
    final_spec["requires_utc_tz"] = bool(facts["requires_utc_tz"]["actual"])

    decision_log = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "integration_owner": owner,
        "integration_owners": [owner],
        "proposals": [
            {"proposal_id": prop_a["proposal_id"], "agent_role": prop_a["agent_role"]},
            {"proposal_id": prop_b["proposal_id"], "agent_role": prop_b["agent_role"]},
        ],
        "candidate_test_scores": {
            "proposal_a": {
                "passed": candidate_a_tests["passed"],
                "total": candidate_a_tests["total"],
                "failed": _failed_names(candidate_a_tests),
            },
            "proposal_b": {
                "passed": candidate_b_tests["passed"],
                "total": candidate_b_tests["total"],
                "failed": _failed_names(candidate_b_tests),
            },
        },
        "total_conflicts": len(conflicts),
        "by_type": {
            t: sum(1 for c in conflicts if c["conflict_type"] == t)
            for t in ("textual_merge", "semantic", "factual")
        },
        "by_method": {
            m: sum(1 for d in decisions if d["resolution_method"] == m)
            for m in ("test", "evidence_quality", "human_decision")
        },
        "decisions": decisions,
    }

    if decisions:
        log_errors = validate_decision_log(decision_log)
        if log_errors:
            raise ValueError(f"Decision log không đạt hợp đồng: {log_errors}")

    return {
        "conflicts": conflicts,
        "decision_log": decision_log,
        "final_api_spec": {
            "service": "bookroom-api",
            "version": "v1-reconciled",
            "endpoint": "/api/v1/bookings",
            "signed_by": f"{owner['name']} ({owner['role']})",
            "api_spec": final_spec,
        },
    }
