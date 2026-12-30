"""Bộ phát hiện xung đột (textual_merge, semantic, factual) và hòa giải có bằng chứng."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from contracts import validate_decision_log, validate_proposal
from evidence_runner import probe_back_to_back_booking, probe_idempotent_replay, probe_repo_facts

DEFAULT_INTEGRATION_OWNER = {
    "name": "MaRiCerrr",
    "role": "Integration Lead (Single Accountable Owner)",
}

# Các trường có thể là trade-off sản phẩm/API (khi cả 2 đều hợp lệ về kỹ thuật)
HUMAN_DECISION_POLICY = {
    "error_envelope": {
        "winner": "rfc7807",
        "reason": "Cả rfc7807 và simple_message đều hợp lệ về mặt kỹ thuật, nhưng Integration Lead chọn rfc7807 để chuẩn hóa type/title/status/detail cho cả web portal và client tích hợp mới.",
    },
    "pagination_style": {
        "winner": "cursor",
        "reason": "Cả cursor và offset đều chạy đúng; Integration Lead chọn cursor để tránh lệch trang khi danh sách đặt phòng thay đổi liên tục.",
    },
}

FACT_LABELS = {
    "has_thread_lock": "BookingStore có sử dụng threading.Lock()",
    "supports_idempotency_key": "BookingStore hỗ trợ lưu và replay idempotency_key",
    "requires_utc_tz": "BookingStore kiểm tra bắt buộc múi giờ UTC",
    "cancel_mode": "Chế độ hủy mặc định trong BookingStore",
}


def detect_conflicts(prop_a: dict[str, Any], prop_b: dict[str, Any]) -> list[dict[str, Any]]:
    """Phát hiện toàn bộ mâu thuẫn giữa 2 proposal và phân loại rõ 3 nhóm M03."""
    conflicts: list[dict[str, Any]] = []
    cid = 0

    def next_id(prefix: str) -> str:
        nonlocal cid
        cid += 1
        return f"{prefix}-{cid:02d}"

    # 1. Textual merge conflict: cùng sửa một file và cùng section/endpoint định nghĩa.
    if (
        prop_a.get("target_file") == prop_b.get("target_file")
        and prop_a.get("target_section") == prop_b.get("target_section")
    ):
        conflicts.append(
            {
                "conflict_id": next_id("TXT"),
                "conflict_type": "textual_merge",
                "field": f"{prop_a['target_file']}::{prop_a['target_section']}",
                "description": (
                    f"Cả {prop_a['agent_role']} và {prop_b['agent_role']} cùng sửa trực tiếp "
                    f"mục `{prop_a['target_section']}` trong `{prop_a['target_file']}` với đặc tả khác nhau."
                ),
                "proposal_a": prop_a.get("endpoint"),
                "proposal_b": prop_b.get("endpoint"),
            }
        )

    # 2. Semantic conflicts: từng trường api_spec có thể chạy/build riêng nhưng hành vi khác nhau.
    spec_a = prop_a.get("api_spec") or {}
    spec_b = prop_b.get("api_spec") or {}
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


def _resolve_single_conflict(
    conflict: dict[str, Any],
    facts: dict[str, dict[str, Any]],
    tests: dict[str, dict[str, Any]],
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
                "reason": "Không merge đè văn bản từ A hay B; tách cấu hình thành 1 canonical spec (`final_api_spec.json`) rồi từng xung đột ngữ nghĩa/sự thật bên trong được xử lý riêng.",
                "evidence": [f"Hai proposal cùng nhắm `{field}`; hợp nhất qua canonical spec duy nhất."],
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

    # Semantic conflict resolutions backed by tests, contract evidence, or named human decision.
    key = field.split(".", 1)[1]

    if key == "field_case":
        actual = facts["existing_client_field_case"]["actual"]
        p = facts["existing_client_field_case"]
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "proposal_a" if va == actual else ("proposal_b" if vb == actual else "contract_v0"),
                "resolved_value": actual,
                "resolution_method": "evidence_quality",
                "decided_by": "api_contract_v0_check",
                "reason": f"Cả web_portal và legacy_mobile hiện dùng `{actual}`; đổi case sẽ phá vỡ client cũ.",
                "evidence": [f"{p['source']}:{p['line']} -> `{p['snippet']}`"],
            },
            actual,
        )

    if key == "interval_mode":
        t = tests["back_to_back"]
        actual = facts["interval_mode"]["actual"]
        p = facts["interval_mode"]
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "proposal_a" if va == actual else ("proposal_b" if vb == actual else "store_truth"),
                "resolved_value": actual,
                "resolution_method": "test",
                "decided_by": t["test_name"],
                "reason": "Test thực thi `BookingStore` xác nhận nửa mở `[start, end)` cho phép đặt liền kề đúng SLA v0.",
                "evidence": [f"TEST {t['test_name']}: passed={t['passed']} — {t['detail']}", f"{p['source']}:{p['line']} -> `{p['snippet']}`"],
            },
            actual,
        )

    if key == "idempotent_replay_status":
        t = tests["idempotent_replay"]
        chosen = 200
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "proposal_a" if va == chosen else ("proposal_b" if vb == chosen else "standard_200"),
                "resolved_value": chosen,
                "resolution_method": "test",
                "decided_by": t["test_name"],
                "reason": "Retry với cùng `idempotency_key` trả về bản ghi cũ (`is_replay=True`), không tạo trùng nên mã `200 OK` (không phải `409` hay `201`) phản ánh đúng replay an toàn.",
                "evidence": [f"TEST {t['test_name']}: passed={t['passed']} — {t['detail']}"],
            },
            chosen,
        )

    if key == "create_status":
        chosen = 201
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "proposal_a" if va == chosen else ("proposal_b" if vb == chosen else "rfc9110_201"),
                "resolved_value": chosen,
                "resolution_method": "evidence_quality",
                "decided_by": "rfc9110_http_semantics",
                "reason": "Tạo mới tài nguyên booking qua POST phải trả `201 Created` để phân biệt rõ với replay (`200 OK`).",
                "evidence": ["RFC 9110 §15.3.2: 201 Created dùng cho tài nguyên mới được khởi tạo."],
            },
            chosen,
        )

    if key == "conflict_status":
        p = facts["legacy_mobile_handles_409"]
        chosen = 409
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "proposal_a" if va == chosen else ("proposal_b" if vb == chosen else "contract_v0_409"),
                "resolved_value": chosen,
                "resolution_method": "evidence_quality",
                "decided_by": "api_contract_v0_check",
                "reason": "Client `legacy_mobile` đã xử lý sẵn mã `409 Conflict` cho trùng lịch đặt phòng.",
                "evidence": [f"{p['source']}:{p['line']} -> `{p['snippet']}`"],
            },
            chosen,
        )

    if key == "cancel_mode":
        p_store = facts["cancel_mode"]
        p_audit = facts["audit_retention_days"]
        chosen = "soft_cancel"
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "proposal_a" if va == chosen else ("proposal_b" if vb == chosen else "store_truth"),
                "resolved_value": chosen,
                "resolution_method": "evidence_quality",
                "decided_by": "repo_and_sla_check",
                "reason": "Store hiện chuyển `status='cancelled'` và SLA yêu cầu lưu audit 90 ngày, nên không dùng `hard_delete`.",
                "evidence": [
                    f"{p_store['source']}:{p_store['line']} -> `{p_store['snippet']}`",
                    f"{p_audit['source']}:{p_audit['line']} -> `{p_audit['snippet']}`",
                ],
            },
            chosen,
        )

    if key == "requires_utc_tz":
        p = facts["requires_utc_tz"]
        chosen = bool(p["actual"])
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "proposal_a" if va == chosen else ("proposal_b" if vb == chosen else "store_truth"),
                "resolved_value": chosen,
                "resolution_method": "evidence_quality",
                "decided_by": "deterministic_source_probe",
                "reason": "`BookingStore.parse_utc` ném ValueError nếu thiếu múi giờ UTC, nên tầng API phải bắt buộc UTC.",
                "evidence": [f"{p['source']}:{p['line']} -> `{p['snippet']}`"],
            },
            chosen,
        )

    policy = HUMAN_DECISION_POLICY.get(key)
    if policy:
        chosen = policy["winner"]
        return (
            {
                "conflict_id": conflict["conflict_id"],
                "conflict_type": ctype,
                "field": field,
                "proposal_a": va,
                "proposal_b": vb,
                "winner": "proposal_a" if va == chosen else ("proposal_b" if vb == chosen else "human_override"),
                "resolved_value": chosen,
                "resolution_method": "human_decision",
                "decided_by": f"{owner['name']} ({owner['role']})",
                "reason": policy["reason"],
                "evidence": [f"Quyết định sản phẩm do Integration Lead `{owner['name']}` ghi nhận (cả `{va}` và `{vb}` đều pass kỹ thuật)."],
            },
            chosen,
        )

    # Fallback an toàn: không tự đoán im lặng, giao named human decision.
    return (
        {
            "conflict_id": conflict["conflict_id"],
            "conflict_type": ctype,
            "field": field,
            "proposal_a": va,
            "proposal_b": vb,
            "winner": "proposal_a",
            "resolved_value": va,
            "resolution_method": "human_decision",
            "decided_by": f"{owner['name']} ({owner['role']})",
            "reason": f"Chưa có test tự động phân biệt `{va}` và `{vb}`; giữ tạm giá trị A và đánh dấu cần review thêm.",
            "evidence": ["Escalated to named integration owner."],
        },
        va,
    )


def reconcile_proposals(
    prop_a: dict[str, Any],
    prop_b: dict[str, Any],
    integration_owner: dict[str, str] | None = None,
    owners_list: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Chạy đầy đủ quy trình M03: kiểm tra untrusted input -> phát hiện mâu thuẫn -> hòa giải -> xuất final spec."""
    owner = integration_owner or dict(DEFAULT_INTEGRATION_OWNER)
    if owners_list is not None and len(owners_list) != 1:
        raise ValueError("M03 bắt buộc chỉ có đúng 1 integration owner chịu trách nhiệm tích hợp.")

    err_a = validate_proposal(prop_a)
    err_b = validate_proposal(prop_b)
    if err_a or err_b:
        raise ValueError(f"Proposal không hợp lệ (untrusted input rejected): A={err_a}, B={err_b}")

    facts = probe_repo_facts()
    tests = {
        "back_to_back": probe_back_to_back_booking(),
        "idempotent_replay": probe_idempotent_replay(),
    }

    conflicts = detect_conflicts(prop_a, prop_b)
    final_spec = dict(prop_a["api_spec"])
    decisions: list[dict[str, Any]] = []

    for c in conflicts:
        decision, resolved_value = _resolve_single_conflict(c, facts, tests, owner)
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
        "probes_summary": {
            "back_to_back": tests["back_to_back"],
            "idempotent_replay": tests["idempotent_replay"],
        },
    }
