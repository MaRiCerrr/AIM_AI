"""Kiểm thử offline (không gọi Gemini API) cho kiến trúc Subagents bài A07."""
import json
from pathlib import Path
import threading
import unittest

from agent import run_coordinator
from subagents import (
    FORBIDDEN_SUBAGENT_TOOLS,
    load_all_specs,
    load_subagent_spec,
    run_delegation_batch,
    run_subagent,
    verify_evidence,
    verify_schema,
)
from tao_du_lieu import generate
from tools import ReadOnlyDataStore

HERE = Path(__file__).resolve().parent


def _output_step(text: str) -> dict:
    return {
        "usage": {"total_input_tokens": 120, "total_output_tokens": 45},
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}],
    }


class TestSubagents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (HERE / "du-lieu" / "logs" / "api-gateway.log").exists():
            generate()
        cls.store = ReadOnlyDataStore(HERE / "du-lieu")
        cls.specs = load_all_specs(HERE / "subagents")

    def test_load_specs_minimal_tools_and_no_recursing(self):
        self.assertEqual(set(self.specs.keys()), {"log-investigator", "config-auditor"})
        for spec in self.specs.values():
            self.assertTrue(spec.description)
            self.assertFalse(set(spec.tools) & FORBIDDEN_SUBAGENT_TOOLS)
        self.assertEqual(set(self.specs["log-investigator"].tools), {"search_log", "read_log_range"})
        self.assertEqual(set(self.specs["config-auditor"].tools), {"read_doc"})

    def test_sandbox_blocks_path_traversal_and_cross_scope(self):
        msg, err = self.store.execute("read_doc", {"file": "../logs/api-gateway.log"}, ["read_doc"])
        self.assertTrue(err)
        self.assertIn("không được phép", msg)

        msg2, err2 = self.store.execute("read_doc", {"file": "config.yaml"}, ["search_log"])
        self.assertTrue(err2)
        self.assertIn("[DENY]", msg2)

    def test_verify_schema_rejects_missing_fields(self):
        ok, errs = verify_schema("log-investigator", {"log_file": "api-gateway.log"})
        self.assertFalse(ok)
        self.assertTrue(len(errs) >= 5)

    def test_verify_evidence_catches_hallucinated_line(self):
        bad_payload = {
            "log_file": "api-gateway.log",
            "severity": "critical",
            "error_signature": "db_pool_exhausted",
            "first_seen": "2026-12-29T08:31:24Z",
            "root_cause": "Cạn connection pool.",
            "evidence": [{"line": 628, "excerpt": "DÒNG BỊA KHÔNG TỒN TẠI"}],
            "confidence": "high",
            "recommended_check": "config.yaml",
        }
        ok, checks = verify_evidence("log-investigator", bad_payload, self.store)
        self.assertFalse(ok)
        self.assertIn("không xuất hiện", checks[0]["reason"])

        good_payload = dict(bad_payload, evidence=[{"line": 628, "excerpt": "reason=db_pool_exhausted"}])
        ok2, _ = verify_evidence("log-investigator", good_payload, self.store)
        self.assertTrue(ok2)

    def test_subagent_runs_in_isolated_context(self):
        seen_inputs = []

        def fake_model(system, steps, tools, max_tokens, model=None):
            seen_inputs.append(list(steps))
            if len(steps) == 1:
                self.assertEqual([t["name"] for t in tools], ["search_log", "read_log_range"])
                return {
                    "usage": {"total_input_tokens": 50, "total_output_tokens": 20},
                    "steps": [{"type": "function_call", "id": "c1", "name": "search_log",
                               "arguments": {"file": "api-gateway.log", "pattern": "db_pool_exhausted"}}],
                }
            return _output_step(json.dumps({
                "log_file": "api-gateway.log",
                "severity": "high",
                "error_signature": "db_pool_exhausted",
                "first_seen": "2026-12-29T08:31:24Z",
                "root_cause": "Pool DB đầy 20/20.",
                "evidence": [{"line": 628, "excerpt": "reason=db_pool_exhausted"}],
                "confidence": "high",
                "recommended_check": "config.yaml",
            }))

        res = run_subagent(self.specs["log-investigator"], "Điều tra api-gateway.log", self.store, model_fn=fake_model)
        self.assertTrue(res["context_isolated"])
        self.assertTrue(res["schema_ok"])
        self.assertTrue(res["evidence_ok"])
        self.assertEqual(len(seen_inputs[0]), 1)
        self.assertGreater(res["raw_tool_chars"], res["summary_chars"])

    def test_parallel_for_independent_and_sequential_for_dependent(self):
        barrier = threading.Barrier(2, timeout=2.0)

        def parallel_model(system, steps, tools, max_tokens, model=None):
            barrier.wait()  # Chỉ qua được nếu 2 task thực sự chạy song song.
            return _output_step(json.dumps({
                "log_file": "api-gateway.log" if "api-gateway" in steps[0]["content"][0]["text"] else "booking-worker.log",
                "severity": "high",
                "error_signature": "err",
                "first_seen": "2026-12-29T08:00:00Z",
                "root_cause": "mock",
                "evidence": [{"line": 628, "excerpt": "reason=db_pool_exhausted"}]
                if "api-gateway" in steps[0]["content"][0]["text"]
                else [{"line": 748, "excerpt": "error=duplicate_key"}],
                "confidence": "high",
                "recommended_check": "config.yaml",
            }))

        batch_par = run_delegation_batch(
            [
                {"id": "t1", "subagent": "log-investigator", "brief": "Đọc api-gateway.log"},
                {"id": "t2", "subagent": "log-investigator", "brief": "Đọc booking-worker.log"},
            ],
            self.specs,
            self.store,
            model_fn=parallel_model,
        )
        self.assertEqual(batch_par["mode"], "parallel")
        self.assertTrue(all(r["evidence_ok"] for r in batch_par["results"]))

        order = []

        def seq_model(system, steps, tools, max_tokens, model=None):
            text = steps[0]["content"][0]["text"]
            order.append(text)
            if "config.yaml" in text:
                return _output_step(json.dumps({
                    "version": "2.4.1",
                    "matches_log_symptom": True,
                    "relevant_findings": [{"file": "config.yaml", "line": 4, "excerpt": "db_pool_max: 20", "note": "Pool dùng chung"}],
                    "conclusion": "Khớp.",
                }))
            return _output_step(json.dumps({
                "log_file": "api-gateway.log",
                "severity": "high",
                "error_signature": "db_pool_exhausted",
                "first_seen": "2026-12-29T08:31:24Z",
                "root_cause": "Pool đầy",
                "evidence": [{"line": 628, "excerpt": "reason=db_pool_exhausted"}],
                "confidence": "high",
                "recommended_check": "config.yaml",
            }))

        batch_seq = run_delegation_batch(
            [
                {"id": "t1", "subagent": "log-investigator", "brief": "Đọc api-gateway.log"},
                {"id": "t2", "subagent": "config-auditor", "brief": "Đọc config.yaml", "depends_on": ["t1"]},
            ],
            self.specs,
            self.store,
            model_fn=seq_model,
        )
        self.assertEqual(batch_seq["mode"], "sequential")
        self.assertEqual(order, ["Đọc api-gateway.log", "Đọc config.yaml"])

    def test_coordinator_end_to_end_mock(self):
        state = {"phase": 0}

        def mock_all(system, steps, tools, max_tokens, model=None):
            tool_names = {t["name"] for t in tools}
            if "delegate_parallel" in tool_names:
                state["phase"] += 1
                if state["phase"] == 1:
                    return {
                        "usage": {"total_input_tokens": 100, "total_output_tokens": 40},
                        "steps": [{"type": "function_call", "id": "m1", "name": "delegate_parallel", "arguments": {
                            "tasks": [
                                {"id": "p1", "subagent": "log-investigator", "brief": "Đọc api-gateway.log"},
                                {"id": "p2", "subagent": "log-investigator", "brief": "Đọc booking-worker.log"},
                            ]
                        }}],
                    }
                if state["phase"] == 2:
                    return {
                        "usage": {"total_input_tokens": 160, "total_output_tokens": 35},
                        "steps": [{"type": "function_call", "id": "m2", "name": "delegate_single", "arguments": {
                            "id": "p3", "subagent": "config-auditor", "brief": "Đối chiếu config.yaml", "depends_on": "p1"
                        }}],
                    }
                if state["phase"] == 3:
                    return {
                        "usage": {"total_input_tokens": 190, "total_output_tokens": 20},
                        "steps": [{"type": "function_call", "id": "m3", "name": "verify_line", "arguments": {
                            "scope": "logs", "file": "api-gateway.log", "line": 628
                        }}],
                    }
                return _output_step("Báo cáo mock đã xác minh.")

            if "read_doc" in tool_names:
                return _output_step(json.dumps({
                    "version": "2.4.1",
                    "matches_log_symptom": True,
                    "relevant_findings": [{"file": "config.yaml", "line": 4, "excerpt": "db_pool_max: 20", "note": "Giới hạn 20 kết nối"}],
                    "conclusion": "Khớp với lỗi 503.",
                }))
            fname = "api-gateway.log" if "api-gateway" in steps[0]["content"][0]["text"] else "booking-worker.log"
            ev = {"line": 628, "excerpt": "reason=db_pool_exhausted"} if fname == "api-gateway.log" else {"line": 748, "excerpt": "error=duplicate_key"}
            return _output_step(json.dumps({
                "log_file": fname,
                "severity": "high",
                "error_signature": "mock",
                "first_seen": "2026-12-29T08:30:00Z",
                "root_cause": "mock",
                "evidence": [ev],
                "confidence": "high",
                "recommended_check": "config.yaml",
            }))

        res = run_coordinator("Điều tra mock", self.store, self.specs, model_fn=mock_all)
        self.assertEqual(res["status"], "done")
        self.assertEqual(len(res["delegations"]), 2)
        self.assertEqual(res["delegations"][0]["mode"], "parallel")
        self.assertEqual(len(res["verifications"]), 1)
        self.assertTrue(res["verifications"][0]["ok"])


if __name__ == "__main__":
    unittest.main()
