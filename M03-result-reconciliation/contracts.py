"""Kiểm tra hợp đồng dữ liệu cho proposal (coi như untrusted input) và decision log."""
from __future__ import annotations

import json
import re
from typing import Any

REQUIRED_PROPOSAL_TOP = (
    "proposal_id",
    "agent_role",
    "target_file",
    "target_section",
    "summary",
    "endpoint",
    "api_spec",
    "factual_claims",
    "rationale",
)

REQUIRED_API_SPEC = (
    "field_case",
    "create_status",
    "idempotent_replay_status",
    "conflict_status",
    "interval_mode",
    "cancel_mode",
    "error_envelope",
    "requires_utc_tz",
    "pagination_style",
)

REQUIRED_FACT_KEYS = (
    "supports_idempotency_key",
    "has_thread_lock",
    "cancel_mode",
    "requires_utc_tz",
)

ALLOWED_RESOLUTION_METHODS = {"test", "evidence_quality", "human_decision"}
ALLOWED_CONFLICT_TYPES = {"textual_merge", "semantic", "factual"}

ALLOWED_VALUES = {
    "field_case": {"snake_case", "camelCase"},
    "create_status": {200, 201},
    "idempotent_replay_status": {200, 201, 409},
    "conflict_status": {400, 409, 422},
    "interval_mode": {"half_open", "closed"},
    "cancel_mode": {"soft_cancel", "hard_delete"},
    "error_envelope": {"rfc7807", "simple_message"},
    "pagination_style": {"cursor", "offset"},
}


def parse_json_object(raw: str) -> tuple[dict[str, Any] | None, str | None]:
    """Parse JSON chặt chẽ từ output LLM (untrusted input); chấp nhận bọc markdown ```json```."""
    text = (raw or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if m:
        text = m.group(1).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return None, f"JSON không hợp lệ: {e}"
    if not isinstance(data, dict):
        return None, "Output phải là JSON object"
    return data, None


def validate_proposal(proposal: dict[str, Any]) -> list[str]:
    """Kiểm tra schema đầy đủ cho một đề xuất API từ agent song song."""
    errors: list[str] = []
    if not isinstance(proposal, dict):
        return ["Proposal phải là dict"]

    for key in REQUIRED_PROPOSAL_TOP:
        if key not in proposal or proposal[key] in (None, "", []):
            errors.append(f"Thiếu trường bắt buộc: {key}")

    api_spec = proposal.get("api_spec")
    if not isinstance(api_spec, dict):
        errors.append("api_spec phải là dict")
    else:
        for key in REQUIRED_API_SPEC:
            if key not in api_spec:
                errors.append(f"Thiếu api_spec.{key}")
            elif key in ALLOWED_VALUES and api_spec[key] not in ALLOWED_VALUES[key]:
                errors.append(f"api_spec.{key}={api_spec[key]!r} không nằm trong {sorted(map(str, ALLOWED_VALUES[key]))}")
        if "requires_utc_tz" in api_spec and not isinstance(api_spec["requires_utc_tz"], bool):
            errors.append("api_spec.requires_utc_tz phải là bool")

    claims = proposal.get("factual_claims")
    if not isinstance(claims, dict):
        errors.append("factual_claims phải là dict")
    else:
        for key in REQUIRED_FACT_KEYS:
            if key not in claims:
                errors.append(f"Thiếu factual_claims.{key}")

    if "rationale" in proposal and (not isinstance(proposal["rationale"], str) or len(proposal["rationale"].strip()) < 20):
        errors.append("rationale quá ngắn (< 20 ký tự)")

    return errors


def validate_decision_log(log: dict[str, Any]) -> list[str]:
    """Đảm bảo có đúng 1 integration owner và mọi quyết định đều có lý do + bằng chứng."""
    errors: list[str] = []
    owner = log.get("integration_owner")
    if not isinstance(owner, dict) or not owner.get("name") or not owner.get("role"):
        errors.append("Thiếu integration_owner (name + role)")
    if isinstance(log.get("integration_owners"), list) and len(log["integration_owners"]) != 1:
        errors.append("Chỉ được phép có đúng 1 người chịu trách nhiệm tích hợp")

    decisions = log.get("decisions")
    if not isinstance(decisions, list) or not decisions:
        errors.append("decisions phải là list không rỗng")
        return errors

    for i, d in enumerate(decisions):
        if d.get("conflict_type") not in ALLOWED_CONFLICT_TYPES:
            errors.append(f"decisions[{i}].conflict_type không hợp lệ: {d.get('conflict_type')}")
        if d.get("resolution_method") not in ALLOWED_RESOLUTION_METHODS:
            errors.append(f"decisions[{i}].resolution_method không hợp lệ: {d.get('resolution_method')}")
        if not d.get("reason") or len(str(d.get("reason")).strip()) < 10:
            errors.append(f"decisions[{i}].reason thiếu hoặc quá ngắn")
        if not d.get("evidence"):
            errors.append(f"decisions[{i}].evidence thiếu bằng chứng")
        if not d.get("decided_by"):
            errors.append(f"decisions[{i}].decided_by thiếu người/cơ chế quyết định")
    return errors
