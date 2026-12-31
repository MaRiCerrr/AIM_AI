"""Kiểm thử offline cho M02 · Delegation contracts (không gọi Gemini API)."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import unittest

from contracts import (
    load_brief,
    validate_brief,
    validate_output_contract,
    verify_evidence,
)
from delegator import delegate_task
from tools import ReadOnlyCodeStore

HERE = Path(__file__).resolve().parent
BRIEFS = HERE / "briefs"


def _make_valid_sec_payload(brief: dict) -> dict:
    return {
        "brief_id": brief["brief_id"],
        "role": brief["role"],
        "status": "completed",
        "summary": "Phát hiện SQL injection và path traversal.",
        "scope_checked": ["SQL injection", "Path traversal", "Command injection", "Hardcoded secret/auth"],
        "out_of_scope_skipped": ["N+1 query", "Regex in loop"],
        "findings": [
            {
                "id": "SEC-1",
                "category": "sql_injection",
                "severity": "critical",
                "title": "SQL Injection via f-string",
                "file": "target_service/search_service.py",
                "line_start": 25,
                "line_end": 27,
                "snippet": "sql = f\"SELECT id, name, capacity FROM rooms WHERE name LIKE '%{query}%'\"",
                "impact": "Kẻ tấn công có thể đọc/xóa dữ liệu.",
                "recommendation": "Dùng parameterized query.",
                "confidence": "high",
            }
        ],
        "stop_reason": "completed_within_budget",
        "provenance": {
            "brief_id": brief["brief_id"],
            "input_sha256": brief["inputs"][0]["sha256"],
            "source_file": brief["inputs"][0]["path"],
        },
    }


def _model_reply_text(text: str, inp: int = 100, out: int = 80) -> dict:
    return {
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}],
        "usage": {"total_input_tokens": inp, "total_output_tokens": out, "total_tokens": inp + out},
    }


def _model_reply_tool(call_id: str, name: str, args: dict, inp: int = 60, out: int = 20) -> dict:
    return {
        "steps": [{"type": "function_call", "id": call_id, "name": name, "arguments": args}],
        "usage": {"total_input_tokens": inp, "total_output_tokens": out, "total_tokens": inp + out},
    }


class TestM02DelegationContracts(unittest.TestCase):
    def setUp(self) -> None:
        self.sec_brief = load_brief(BRIEFS / "security_review.json")
        self.perf_brief = load_brief(BRIEFS / "performance_review.json")

    def test_both_briefs_are_valid_with_real_hashes(self) -> None:
        for brief in (self.sec_brief, self.perf_brief):
            ok, errs = validate_brief(brief, base_dir=HERE, verify_hashes=True)
            self.assertTrue(ok, f"{brief['brief_id']} lỗi: {errs}")

    def test_missing_required_field_rejected(self) -> None:
        bad = copy.deepcopy(self.sec_brief)
        del bad["stop_condition"]
        ok, errs = validate_brief(bad, base_dir=HERE)
        self.assertFalse(ok)
        self.assertTrue(any("stop_condition" in e for e in errs))

    def test_forbidden_delegation_or_write_tool_rejected(self) -> None:
        bad = copy.deepcopy(self.sec_brief)
        bad["allowed_tools"].append("delegate_task")
        ok, errs = validate_brief(bad, base_dir=HERE)
        self.assertFalse(ok)
        self.assertTrue(any("delegate_task" in e for e in errs))

    def test_depth_cap_enforced(self) -> None:
        bad = copy.deepcopy(self.sec_brief)
        bad["delegation_depth"] = 2
        ok, errs = validate_brief(bad, base_dir=HERE)
        self.assertFalse(ok)
        self.assertTrue(any("delegation_depth" in e for e in errs))

    def test_hash_mismatch_rejected(self) -> None:
        bad = copy.deepcopy(self.sec_brief)
        bad["inputs"][0]["sha256"] = "0" * 64
        ok, errs = validate_brief(bad, base_dir=HERE, verify_hashes=True)
        self.assertFalse(ok)
        self.assertTrue(any("SHA-256" in e for e in errs))

    def test_tool_sandbox_blocks_traversal_and_denied_tool(self) -> None:
        store = ReadOnlyCodeStore(HERE / "target_service")
        res1, err1 = store.execute("read_file_lines", {"file": "../README.md", "start_line": 1, "end_line": 5}, ["read_file_lines"])
        self.assertTrue(err1)
        self.assertIn("ACCESS_DENIED", res1)
        res2, err2 = store.execute("write_file", {"file": "x.py"}, ["read_file_lines"])
        self.assertTrue(err2)
        self.assertIn("TOOL_DENIED", res2)

    def test_valid_output_and_evidence_pass(self) -> None:
        payload = _make_valid_sec_payload(self.sec_brief)
        c_ok, c_errs = validate_output_contract(self.sec_brief, payload)
        self.assertTrue(c_ok, c_errs)
        e_ok, e_checks = verify_evidence(payload, base_dir=HERE)
        self.assertTrue(e_ok, e_checks)

    def test_hallucinated_snippet_rejected(self) -> None:
        payload = _make_valid_sec_payload(self.sec_brief)
        payload["findings"][0]["snippet"] = "cursor.execute('DROP TABLE users')"
        e_ok, e_checks = verify_evidence(payload, base_dir=HERE)
        self.assertFalse(e_ok)
        self.assertFalse(e_checks[0]["verified"])

    def test_out_of_scope_category_and_transcript_leak_rejected(self) -> None:
        payload = _make_valid_sec_payload(self.sec_brief)
        payload["findings"][0]["category"] = "n_plus_one_query"
        payload["transcript"] = ["full conversation leak"]
        ok, errs = validate_output_contract(self.sec_brief, payload)
        self.assertFalse(ok)
        self.assertTrue(any("ngoài phạm vi" in e for e in errs))
        self.assertTrue(any("condensed_only" in e for e in errs))

    def test_retry_once_with_refined_brief_succeeds(self) -> None:
        bad_payload = _make_valid_sec_payload(self.sec_brief)
        bad_payload["findings"][0]["snippet"] = "fake line not in source"
        good_payload = _make_valid_sec_payload(self.sec_brief)

        calls = [
            _model_reply_tool("c1", "read_file_lines", {"file": "search_service.py", "start_line": 1, "end_line": 91}),
            _model_reply_text(json.dumps(bad_payload)),
            _model_reply_text(json.dumps(good_payload)),
        ]
        seen_prompts: list[str] = []

        def fake_model(system, steps, tools, output_tokens):
            seen_prompts.append(steps[0]["content"][0]["text"])
            return calls.pop(0)

        res = delegate_task(self.sec_brief, base_dir=HERE, run_id="test-retry", model_fn=fake_model)
        self.assertEqual(res["status"], "accepted")
        self.assertEqual(res["attempts_count"], 2)
        self.assertIn("fail bằng chứng", seen_prompts[-1])
        self.assertIn("LẦN CHẠY TRƯỚC KHÔNG ĐẠT HỢP ĐỒNG", seen_prompts[-1])
        self.assertEqual(res["coverage"]["caught"], 1)

    def test_persistent_failure_escalates_after_one_retry(self) -> None:
        bad_payload = _make_valid_sec_payload(self.sec_brief)
        bad_payload["findings"][0]["snippet"] = "still hallucinated"
        seq = [
            _model_reply_text(json.dumps(bad_payload)),
            _model_reply_text(json.dumps(bad_payload)),
            _model_reply_text(json.dumps(bad_payload)),  # không được gọi tới
        ]

        def fake_model(system, steps, tools, output_tokens):
            return seq.pop(0)

        res = delegate_task(self.sec_brief, base_dir=HERE, run_id="test-esc", model_fn=fake_model)
        self.assertEqual(res["status"], "escalated")
        self.assertEqual(res["attempts_count"], 2)
        self.assertEqual(len(seq), 1)  # dừng cứng sau 1 retry

    def test_budget_max_turns_stops_cleanly(self) -> None:
        tight_brief = copy.deepcopy(self.sec_brief)
        tight_brief["effort_budget"]["max_turns"] = 1

        def always_tool(system, steps, tools, output_tokens):
            return _model_reply_tool("c1", "search_code", {"file": "search_service.py", "pattern": "SELECT"})

        res = delegate_task(tight_brief, base_dir=HERE, run_id="test-budget", model_fn=always_tool)
        self.assertEqual(res["status"], "escalated")
        self.assertEqual(res["attempts"][0]["stop_reason"], "max_turns_reached")

    def test_evidence_ok_tracked_independently_when_contract_fails(self) -> None:
        bad_status = _make_valid_sec_payload(self.sec_brief)
        bad_status["status"] = "success"  # ngoài allowed_statuses, nhưng bằng chứng vẫn khớp nguyên văn

        def fake_model(system, steps, tools, output_tokens):
            return _model_reply_text(json.dumps(bad_status))

        res = delegate_task(self.sec_brief, base_dir=HERE, run_id="test-indep", model_fn=fake_model)
        self.assertEqual(res["status"], "escalated")
        self.assertFalse(res["attempts"][0]["contract_ok"])
        self.assertTrue(res["attempts"][0]["evidence_ok"])
        self.assertEqual(res["evidence_verified"], "1/1")

    def test_trivial_or_one_char_evidence_rejected(self) -> None:
        for bad_snippet in ("a", ":", "SELECT", "------------", "   "):
            payload = _make_valid_sec_payload(self.sec_brief)
            payload["findings"][0]["snippet"] = bad_snippet
            ok, checks = verify_evidence(payload, HERE)
            self.assertFalse(ok, f"Snippet quá ngắn/vô nghĩa phải bị từ chối: {bad_snippet!r}")
            self.assertFalse(checks[0]["verified"])


if __name__ == "__main__":
    unittest.main()
