"""Unit test offline cho M03 · Result reconciliation (không gọi API)."""
from __future__ import annotations

import unittest

from contracts import parse_json_object, validate_decision_log, validate_proposal
from evidence_runner import probe_back_to_back_booking, probe_idempotent_replay, probe_repo_facts
from reconciler import DEFAULT_INTEGRATION_OWNER, detect_conflicts, reconcile_proposals
from shared_tests import run_shared_tests


def _sample_a() -> dict:
    return {
        "proposal_id": "M03-PROP-A",
        "agent_role": "api-dx-designer",
        "target_file": "integrated_api.py",
        "target_section": "POST /api/v1/bookings",
        "summary": "Đề xuất tối ưu DX frontend với camelCase và thông báo lỗi gọn.",
        "endpoint": "POST /api/v1/bookings -> 200 {bookingId, status}",
        "api_spec": {
            "field_case": "camelCase",
            "create_status": 200,
            "idempotent_replay_status": 409,
            "conflict_status": 422,
            "interval_mode": "closed",
            "cancel_mode": "hard_delete",
            "error_envelope": "simple_message",
            "requires_utc_tz": False,
            "pagination_style": "offset",
        },
        "factual_claims": {
            "supports_idempotency_key": False,
            "has_thread_lock": False,
            "cancel_mode": "hard_delete",
            "requires_utc_tz": False,
        },
        "rationale": "Ưu tiên DX gọn nhẹ cho frontend TypeScript mới và trả thông điệp lỗi ngắn.",
    }


def _sample_b() -> dict:
    return {
        "proposal_id": "M03-PROP-B",
        "agent_role": "api-reliability-designer",
        "target_file": "integrated_api.py",
        "target_section": "POST /api/v1/bookings",
        "summary": "Đề xuất ưu tiên an toàn đồng thời, RFC 7807 và tương thích ngược v0.",
        "endpoint": "POST /api/v1/bookings (Idempotency-Key) -> 201 {booking_id, status}",
        "api_spec": {
            "field_case": "snake_case",
            "create_status": 201,
            "idempotent_replay_status": 200,
            "conflict_status": 409,
            "interval_mode": "half_open",
            "cancel_mode": "soft_cancel",
            "error_envelope": "rfc7807",
            "requires_utc_tz": True,
            "pagination_style": "cursor",
        },
        "factual_claims": {
            "supports_idempotency_key": True,
            "has_thread_lock": True,
            "cancel_mode": "soft_cancel",
            "requires_utc_tz": True,
        },
        "rationale": "Tuân thủ RFC 9110/7807, giữ tương thích client v0 và bảo toàn audit log 90 ngày.",
    }


class TestM03Offline(unittest.TestCase):
    def test_parse_json_with_markdown_fence(self):
        data, err = parse_json_object('```json\n{"ok": true}\n```')
        self.assertIsNone(err)
        self.assertEqual(data, {"ok": True})

    def test_parse_invalid_json_rejected(self):
        data, err = parse_json_object("không phải json")
        self.assertIsNone(data)
        self.assertIsNotNone(err)

    def test_validate_proposal_valid_and_invalid(self):
        self.assertEqual(validate_proposal(_sample_a()), [])
        bad = _sample_a()
        bad["api_spec"]["create_status"] = 999
        errs = validate_proposal(bad)
        self.assertTrue(any("create_status" in e for e in errs))

    def test_repo_probes_match_ground_truth(self):
        facts = probe_repo_facts()
        self.assertTrue(facts["has_thread_lock"]["actual"])
        self.assertTrue(facts["supports_idempotency_key"]["actual"])
        self.assertTrue(facts["requires_utc_tz"]["actual"])
        self.assertEqual(facts["cancel_mode"]["actual"], "soft_cancel")
        self.assertEqual(facts["interval_mode"]["actual"], "half_open")
        self.assertTrue(probe_back_to_back_booking()["passed"])
        self.assertTrue(probe_idempotent_replay()["passed"])

    def test_detects_all_three_conflict_types(self):
        conflicts = detect_conflicts(_sample_a(), _sample_b())
        types = {c["conflict_type"] for c in conflicts}
        self.assertEqual(types, {"textual_merge", "semantic", "factual"})
        self.assertGreaterEqual(len(conflicts), 10)

    def test_rejects_multiple_integration_owners(self):
        with self.assertRaises(ValueError):
            reconcile_proposals(
                _sample_a(),
                _sample_b(),
                owners_list=[
                    DEFAULT_INTEGRATION_OWNER,
                    {"name": "Other", "role": "Reviewer"},
                ],
            )

    def test_identical_proposals_produce_zero_conflicts(self):
        self.assertEqual(detect_conflicts(_sample_a(), _sample_a()), [])

    def test_reconcile_resolves_behavior_conflicts_by_real_ab_test(self):
        rec = reconcile_proposals(_sample_a(), _sample_b())
        by_field = {d["field"]: d for d in rec["decision_log"]["decisions"]}
        self.assertEqual(by_field["api_spec.interval_mode"]["resolution_method"], "test")
        self.assertEqual(by_field["api_spec.interval_mode"]["resolved_value"], "half_open")
        self.assertEqual(by_field["api_spec.idempotent_replay_status"]["resolution_method"], "test")
        self.assertEqual(by_field["api_spec.idempotent_replay_status"]["resolved_value"], 200)
        self.assertEqual(by_field["api_spec.error_envelope"]["resolution_method"], "test")
        self.assertEqual(by_field["api_spec.error_envelope"]["resolved_value"], "rfc7807")

    def test_reconcile_uses_all_three_resolution_methods(self):
        rec = reconcile_proposals(_sample_a(), _sample_b())
        log = rec["decision_log"]
        self.assertEqual(validate_decision_log(log), [])
        self.assertEqual(len(log["integration_owners"]), 1)
        self.assertGreater(log["by_method"]["test"], 0)
        self.assertGreater(log["by_method"]["evidence_quality"], 0)
        self.assertGreater(log["by_method"]["human_decision"], 0)

    def test_shared_tests_pass_on_reconciled_spec(self):
        rec = reconcile_proposals(_sample_a(), _sample_b())
        shared = run_shared_tests(rec["final_api_spec"])
        self.assertTrue(shared["all_passed"], shared["checks"])
        self.assertEqual(shared["passed"], 8)

    def test_reconcile_overrides_when_both_agents_miss_repo_invariant(self):
        a = _sample_a()
        b = _sample_b()
        a["api_spec"]["interval_mode"] = "closed"
        b["api_spec"]["interval_mode"] = "closed"
        a["api_spec"]["cancel_mode"] = "hard_delete"
        b["api_spec"]["cancel_mode"] = "hard_delete"
        rec = reconcile_proposals(a, b)
        self.assertEqual(rec["final_api_spec"]["api_spec"]["interval_mode"], "half_open")
        self.assertEqual(rec["final_api_spec"]["api_spec"]["cancel_mode"], "soft_cancel")
        shared = run_shared_tests(rec["final_api_spec"])
        self.assertTrue(shared["all_passed"])


if __name__ == "__main__":
    unittest.main()
