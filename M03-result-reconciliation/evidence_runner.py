"""Thu thập bằng chứng xác định (source probes + behavioral tests) trên target_repo."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
TARGET_REPO = HERE / "target_repo"
if str(TARGET_REPO) not in sys.path:
    sys.path.insert(0, str(TARGET_REPO))

import booking_store  # noqa: E402


def _find_line_and_snippet(source: str, needle: str) -> tuple[int | None, str]:
    """Trả về đúng số dòng (1-indexed) và nội dung thật của dòng chứa `needle`."""
    for idx, line in enumerate(source.splitlines(), start=1):
        if needle in line:
            return idx, line.strip()
    return None, ""


def probe_repo_facts(repo_dir: Path = TARGET_REPO) -> dict[str, dict[str, Any]]:
    """Đọc code nguồn thật & contract v0 để xác minh sự thật cho mọi factual claim."""
    store_path = repo_dir / "booking_store.py"
    contract_path = repo_dir / "api_contract_v0.json"

    source = store_path.read_text(encoding="utf-8")
    contract_text = contract_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    contract = json.loads(contract_text)

    fn_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    has_lock = "threading.Lock()" in source
    has_idempotency = "_by_idempotency" in source and "idempotency_key" in source
    has_utc_check = "dt.tzinfo is None" in source
    has_soft_cancel = 'status="cancelled"' in source
    has_half_open = "a0 < b1 and b0 < a1" in source

    lock_line, lock_snip = _find_line_and_snippet(source, "self._lock = threading.Lock()")
    idem_line, idem_snip = _find_line_and_snippet(source, "if idempotency_key and idempotency_key in self._by_idempotency:")
    utc_line, utc_snip = _find_line_and_snippet(source, "if dt.tzinfo is None:")
    cancel_line, cancel_snip = _find_line_and_snippet(source, 'status="cancelled"')
    overlap_line, overlap_snip = _find_line_and_snippet(source, "return a0 < b1 and b0 < a1")

    case_line, case_snip = _find_line_and_snippet(contract_text, '"expects_field_case"')
    h409_line, h409_snip = _find_line_and_snippet(contract_text, '"handles_409_conflict"')
    b2b_line, b2b_snip = _find_line_and_snippet(contract_text, '"back_to_back_bookings_allowed"')
    audit_line, audit_snip = _find_line_and_snippet(contract_text, '"audit_retention_days"')

    return {
        "has_thread_lock": {
            "actual": has_lock,
            "source": "target_repo/booking_store.py",
            "line": lock_line,
            "snippet": lock_snip,
        },
        "supports_idempotency_key": {
            "actual": has_idempotency and ("create" in fn_names),
            "source": "target_repo/booking_store.py",
            "line": idem_line,
            "snippet": idem_snip,
        },
        "requires_utc_tz": {
            "actual": has_utc_check,
            "source": "target_repo/booking_store.py",
            "line": utc_line,
            "snippet": utc_snip,
        },
        "cancel_mode": {
            "actual": "soft_cancel" if has_soft_cancel else "hard_delete",
            "source": "target_repo/booking_store.py",
            "line": cancel_line,
            "snippet": cancel_snip,
        },
        "interval_mode": {
            "actual": "half_open" if has_half_open else "closed",
            "source": "target_repo/booking_store.py",
            "line": overlap_line,
            "snippet": overlap_snip,
        },
        "existing_client_field_case": {
            "actual": contract["existing_clients"]["web_portal"]["expects_field_case"],
            "source": "target_repo/api_contract_v0.json",
            "line": case_line,
            "snippet": case_snip,
        },
        "legacy_mobile_handles_409": {
            "actual": contract["existing_clients"]["legacy_mobile"]["handles_409_conflict"],
            "source": "target_repo/api_contract_v0.json",
            "line": h409_line,
            "snippet": h409_snip,
        },
        "back_to_back_allowed": {
            "actual": contract["sla_notes"]["back_to_back_bookings_allowed"],
            "source": "target_repo/api_contract_v0.json",
            "line": b2b_line,
            "snippet": b2b_snip,
        },
        "audit_retention_days": {
            "actual": contract["sla_notes"]["audit_retention_days"],
            "source": "target_repo/api_contract_v0.json",
            "line": audit_line,
            "snippet": audit_snip,
        },
    }


def probe_back_to_back_booking() -> dict[str, Any]:
    """Chạy thử thực tế đặt 2 khung giờ liền kề [09:00, 10:00) và [10:00, 11:00)."""
    store = booking_store.BookingStore()
    b1, _ = store.create("R1", "u1", "2026-12-31T09:00:00Z", "2026-12-31T10:00:00Z")
    b2, _ = store.create("R1", "u2", "2026-12-31T10:00:00Z", "2026-12-31T11:00:00Z")
    return {
        "test_name": "test_back_to_back_half_open",
        "passed": b1.booking_id != b2.booking_id,
        "detail": "BookingStore chấp nhận đặt liền kề 09:00-10:00 và 10:00-11:00 (half-open [start, end)).",
    }


def probe_idempotent_replay() -> dict[str, Any]:
    """Chạy thử thực tế gửi lặp cùng idempotency_key."""
    store = booking_store.BookingStore()
    b1, r1 = store.create("R1", "u1", "2026-12-31T09:00:00Z", "2026-12-31T10:00:00Z", idempotency_key="idem-1")
    b2, r2 = store.create("R1", "u1", "2026-12-31T09:00:00Z", "2026-12-31T10:00:00Z", idempotency_key="idem-1")
    return {
        "test_name": "test_idempotent_replay",
        "passed": (b1.booking_id == b2.booking_id) and (not r1) and r2,
        "detail": f"Lần 1 is_replay={r1}, lần 2 is_replay={r2}, cùng booking_id={b1.booking_id}.",
    }
