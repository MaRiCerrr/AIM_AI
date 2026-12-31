"""Unit test offline cho W01 — không gọi live API."""
from __future__ import annotations

import json
import unittest
from typing import Any

from gemini import ModelError
from workflow import (
    CACHED_PREFIX_HASH,
    CONFIDENCE_THRESHOLD,
    SHARED_SYSTEM_PREFIX,
    WORKFLOW_STAGES,
    append_dlq,
    compute_remaining_timeout,
    route_ticket,
    run_workflow,
    validate_classification,
    validate_input_ticket,
    validate_test_suite,
)

BUG_TICKET = {
    "id": "TKT-BUG-1",
    "title": "Lỗi đặt trùng phòng họp khi hai người bấm cùng lúc",
    "body": "Hai user cùng bấm xác nhận đặt phòng P302 khung 14:00-15:00 đồng thời và cả hai đều nhận HTTP 200. Kỳ vọng chỉ 1 request thành công HTTP 201 và request sau HTTP 409.",
}

SEC_TICKET = {
    "id": "TKT-SEC-1",
    "title": "User thường hủy được đặt phòng của người khác",
    "body": "DELETE /api/bookings/{id} không kiểm tra owner_id == current_user.id. Kỳ vọng trả HTTP 403 Forbidden.",
}


def _fake_resp(payload: dict[str, Any], in_tok: int = 120, out_tok: int = 80) -> dict[str, Any]:
    return {
        "outputs": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "usage": {"input_tokens": in_tok, "output_tokens": out_tok, "total_tokens": in_tok + out_tok},
        "_attempts": 1,
    }


class TestW01Workflow(unittest.TestCase):
    def test_happy_path_bug_chain_completes(self) -> None:
        calls: list[str] = []

        def fake_llm(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
            calls.append(prompt[:15])
            self.assertTrue(system.startswith(SHARED_SYSTEM_PREFIX))
            if "Phân loại ticket" in system:
                return _fake_resp(
                    {
                        "category": "bug",
                        "priority": "P1",
                        "confidence": 0.94,
                        "rationale": "Hai request đồng thời đều nhận HTTP 200 gây đặt trùng.",
                        "citations": ["cả hai đều nhận HTTP 200"],
                    }
                )
            return _fake_resp(
                {
                    "test_suite_name": "Booking Race Condition Regression",
                    "route": "generate_bug_regression_tests",
                    "tests": [
                        {
                            "id": "TC-01",
                            "title": "Hai request đồng thời đặt cùng khung giờ",
                            "type": "concurrency",
                            "preconditions": "Phòng P302 đang trống",
                            "steps": ["Gửi 2 POST đồng thời", "Kiểm tra mã HTTP trả về"],
                            "expected": "1 request HTTP 201, 1 request HTTP 409",
                            "citations": ["chỉ 1 request thành công HTTP 201"],
                        },
                        {
                            "id": "TC-02",
                            "title": "Đặt lại phòng sau khi request đầu thành công",
                            "type": "negative",
                            "preconditions": "Phòng P302 đã được đặt",
                            "steps": ["Gửi thêm 1 POST cùng khung giờ"],
                            "expected": "Trả HTTP 409 Conflict",
                            "citations": ["request sau HTTP 409"],
                        },
                    ],
                }
            )

        result = run_workflow(BUG_TICKET, llm_call=fake_llm, scenario_label="offline-happy")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["stage_calls"], ["classify", "generate_tests"])
        self.assertEqual(result["routing"]["route"], "generate_bug_regression_tests")
        self.assertEqual(result["cached_prefix_hash"], CACHED_PREFIX_HASH)
        self.assertEqual(result["tokens"]["total_tokens"], 400)
        self.assertIsNone(result["dlq_entry"])
        self.assertEqual(len(calls), 2)

    def test_gate_1_fail_fast_stops_before_generator(self) -> None:
        generator_called = False

        def fake_llm(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
            nonlocal generator_called
            if "Phân loại ticket" in system:
                return _fake_resp(
                    {
                        "category": "database_magic",  # category sai
                        "priority": "P1",
                        "confidence": 1.4,  # vượt phạm vi [0, 1]
                        "rationale": "Lỗi DB",
                        "citations": ["câu bịa không có trong ticket"],  # ungrounded
                    }
                )
            generator_called = True
            raise AssertionError("Không được gọi Stage 3 khi Gate 1 đã trượt!")

        result = run_workflow(BUG_TICKET, llm_call=fake_llm, scenario_label="offline-gate1-fail")
        self.assertEqual(result["status"], "stopped_gate_1")
        self.assertFalse(generator_called)
        self.assertEqual(result["stage_calls"], ["classify"])
        self.assertIsNotNone(result["dlq_entry"])
        self.assertEqual(result["dlq_entry"]["failed_stage"], "gate_1_classification")
        self.assertEqual(len(result["errors"]), 3)

    def test_gate_1_rejects_invalid_json_and_stops(self) -> None:
        def fake_llm(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
            return {"outputs": [{"type": "text", "text": "không phải json đâu"}], "usage": {}}

        result = run_workflow(BUG_TICKET, llm_call=fake_llm)
        self.assertEqual(result["status"], "stopped_gate_1")
        self.assertEqual(result["stage_calls"], ["classify"])
        self.assertIsNotNone(result["dlq_entry"])

    def test_router_low_confidence_escalates_without_generating_tests(self) -> None:
        def fake_llm(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
            self.assertIn("Phân loại ticket", system)
            return _fake_resp(
                {
                    "category": "bug",
                    "priority": "P2",
                    "confidence": CONFIDENCE_THRESHOLD - 0.15,
                    "rationale": "Thiếu thông tin tái hiện.",
                    "citations": ["Hai user cùng bấm xác nhận"],
                }
            )

        result = run_workflow(BUG_TICKET, llm_call=fake_llm)
        self.assertEqual(result["status"], "escalated_low_confidence")
        self.assertEqual(result["routing"]["route"], "escalate_human")
        self.assertEqual(result["stage_calls"], ["classify"])
        self.assertIsNone(result["test_suite"])

    def test_router_docs_skips_generator(self) -> None:
        routing = route_ticket({"category": "docs", "confidence": 0.92})
        self.assertEqual(routing["route"], "escalate_docs_queue")
        self.assertFalse(routing["needs_generator"])

    def test_gate_2_requires_security_negative_test(self) -> None:
        bad_suite = {
            "test_suite_name": "Sec Tests",
            "route": "generate_security_tests",
            "tests": [
                {
                    "id": "TC-01",
                    "title": "Owner hủy phòng bình thường",
                    "type": "positive",
                    "steps": ["Gọi DELETE với owner"],
                    "expected": "HTTP 200",
                    "citations": ["DELETE /api/bookings/{id}"],
                },
                {
                    "id": "TC-02",
                    "title": "Xem lại danh sách",
                    "type": "edge",
                    "steps": ["Gọi GET danh sách"],
                    "expected": "HTTP 200",
                    "citations": ["không kiểm tra owner_id"],
                },
            ],
        }
        ok, errs = validate_test_suite(bad_suite, "generate_security_tests", SEC_TICKET)
        self.assertFalse(ok)
        self.assertTrue(any("security" in e for e in errs))

    def test_input_gate_blocks_malformed_ticket_before_llm(self) -> None:
        def should_not_call(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
            raise AssertionError("Không được gọi LLM khi Input Gate trượt!")

        result = run_workflow({"id": "TKT-BAD", "title": "", "body": ""}, llm_call=should_not_call)
        self.assertEqual(result["status"], "stopped_input_gate")
        self.assertEqual(result["stage_calls"], [])
        self.assertIsNotNone(result["dlq_entry"])

    def test_transient_error_goes_to_dlq_after_retries(self) -> None:
        def fail_transient(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
            raise ModelError("HTTP 503 overloaded", transient=True, status_code=503)

        result = run_workflow(BUG_TICKET, llm_call=fail_transient)
        self.assertEqual(result["status"], "dlq_retry_exhausted")
        self.assertIsNotNone(result["dlq_entry"])

    def test_timeout_guard_stops_workflow(self) -> None:
        def slow_llm(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
            return _fake_resp(
                {
                    "category": "bug",
                    "priority": "P1",
                    "confidence": 0.9,
                    "rationale": "ok",
                    "citations": ["cả hai đều nhận HTTP 200"],
                }
            )

        result = run_workflow(BUG_TICKET, llm_call=slow_llm, run_timeout_s=-1.0)
        self.assertEqual(result["status"], "stopped_timeout")
        self.assertEqual(result["stage_calls"], [])

    def test_gate_2_accepts_multiple_non_adjacent_citations(self) -> None:
        suite = {
            "test_suite_name": "Sec Tests",
            "route": "generate_security_tests",
            "tests": [
                {
                    "id": "TC-01",
                    "title": "Từ chối user thường hủy phòng người khác",
                    "type": "security",
                    "steps": ["User B gọi DELETE phòng của User A"],
                    "expected": "HTTP 403 Forbidden",
                    "citations": [
                        "DELETE /api/bookings/{id} không kiểm tra owner_id",
                        "Kỳ vọng trả HTTP 403 Forbidden",
                    ],
                },
                {
                    "id": "TC-02",
                    "title": "Owner vẫn hủy được phòng của mình",
                    "type": "positive",
                    "steps": ["User A gọi DELETE phòng của chính mình"],
                    "expected": "HTTP 200",
                    "citations": ["owner_id == current_user.id"],
                },
            ],
        }
        ok, errs = validate_test_suite(suite, "generate_security_tests", SEC_TICKET)
        self.assertTrue(ok, errs)

    def test_compute_remaining_timeout_and_append_dlq(self) -> None:
        import tempfile
        import time
        from pathlib import Path

        rem = compute_remaining_timeout(time.monotonic(), 10.0)
        self.assertGreater(rem, 9.0)
        self.assertLessEqual(rem, 10.0)

        with tempfile.TemporaryDirectory() as tmp:
            dlq_path = Path(tmp) / "dlq.jsonl"
            append_dlq({"trace_id": "t1", "ticket_id": "A"}, dlq_path)
            append_dlq({"trace_id": "t2", "ticket_id": "B"}, dlq_path)
            lines = dlq_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)

    def test_workflow_stages_are_unique_acyclic(self) -> None:
        self.assertEqual(len(WORKFLOW_STAGES), len(set(WORKFLOW_STAGES)))

    def _run_with(self, cls: Any, suite: Any = None) -> dict[str, Any]:
        def fake_llm(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
            return _fake_resp(cls if "Phân loại ticket" in system else suite)

        return run_workflow(BUG_TICKET, llm_call=fake_llm)

    def test_wrong_types_stop_at_gate_instead_of_crashing(self) -> None:
        good = {
            "category": "bug",
            "priority": "P1",
            "confidence": 0.9,
            "rationale": "ok",
            "citations": ["cả hai đều nhận HTTP 200"],
        }
        for bad in ({"category": ["bug"]}, {"priority": {"p": 1}}, {"confidence": "0.9"}, {"citations": "HTTP 200"}):
            r = self._run_with({**good, **bad})
            self.assertEqual((r["status"], r["stage_calls"]), ("stopped_gate_1", ["classify"]), bad)
            self.assertIsNotNone(r["dlq_entry"])
        case = {
            "id": "TC-01",
            "title": "t",
            "type": "regression",
            "steps": ["a"],
            "expected": "e",
            "citations": ["cả hai đều nhận HTTP 200"],
        }
        for tests in (5, None, ["x", "y"], [{**case, "type": ["edge"]}, {**case, "id": "TC-02"}], [case, case]):
            r = self._run_with(good, {"test_suite_name": "n", "route": "generate_bug_regression_tests", "tests": tests})
            self.assertEqual((r["status"], r["test_suite"]["tests"]), ("stopped_gate_2", tests))
            self.assertEqual(r["dlq_entry"]["failed_stage"], "gate_2_tests")

    def test_tokens_are_counted_when_json_is_broken(self) -> None:
        r = run_workflow(
            BUG_TICKET,
            llm_call=lambda s, p, n: {"text": "hỏng", "usage": {"input_tokens": 100, "output_tokens": 50}},
        )
        self.assertEqual(r["status"], "stopped_gate_1")
        self.assertEqual(r["tokens"]["total_tokens"], 150)

    def test_hanging_provider_stops_within_run_timeout(self) -> None:
        import gemini
        from unittest import mock

        clock = {"t": 0.0}

        def hang(_req: Any, timeout: float) -> None:
            clock["t"] += timeout
            raise TimeoutError("treo")

        with mock.patch.object(gemini.time, "monotonic", lambda: clock["t"]), mock.patch.object(
            gemini.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s)
        ), mock.patch.object(gemini, "_last_call", -100.0), mock.patch.object(
            gemini, "api_key", lambda: "dummy"
        ), mock.patch.object(gemini.urllib.request, "urlopen", hang):
            r = run_workflow(BUG_TICKET, run_timeout_s=120.0)
        self.assertEqual(r["status"], "dlq_retry_exhausted")
        self.assertLessEqual(clock["t"], 120.0)


if __name__ == "__main__":
    unittest.main()
