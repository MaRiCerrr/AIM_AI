"""Kiểm thử offline cho hệ thống ghi vết, phân loại lỗi và bộ đánh giá A08."""
import unittest

from agent import run_agent
from eval_suite import GRADER_MAP, build_eval_cases, run_eval_cases
from observer import classify_failures, detect_loop_or_oscillation, generate_trace_report, new_trace, add_span
from tao_du_lieu import generate_data
from tools import execute_tool


def _mock(outputs, in_tok=100, out_tok=25):
    steps = []
    for item in outputs:
        if item.get("type") == "text":
            steps.append({"type": "model_output", "content": [{"type": "text", "text": item["text"]}]})
        else:
            steps.append(item)
    return {
        "steps": steps,
        "usage": {
            "total_input_tokens": in_tok,
            "total_output_tokens": out_tok,
            "total_tokens": in_tok + out_tok,
        },
    }


class TestObservability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        generate_data()

    def test_trace_records_required_fields(self):
        calls = iter([
            _mock([{"type": "function_call", "id": "c1", "name": "search_text", "arguments": {"path": "logs/booking-api.log", "query": "db_pool"}}]),
            _mock([{"type": "function_call", "id": "c2", "name": "read_file", "arguments": {"path": "repo/config.yaml", "start_line": 1, "end_line": 12}}]),
            _mock([{"type": "text", "text": "Lỗi 503 do pool cạn tại logs/booking-api.log:88, pool_max=20 ở repo/config.yaml:6."}]),
        ])
        tr = run_agent(
            "happy",
            "Tìm nguyên nhân 503",
            max_turns=5,
            expected_files=["logs/booking-api.log", "repo/config.yaml"],
            model_fn=lambda *_: next(calls),
            model_id="mock-model",
        )
        self.assertTrue(tr.trace_id.startswith("trc-happy-"))
        self.assertEqual(tr.stop_reason, "end_turn")
        self.assertEqual(tr.turns_used, 3)
        self.assertEqual(tr.total_tokens, 375)
        self.assertEqual(tr.failures, [])
        tool_spans = [s for s in tr.spans if s.kind == "tool_call"]
        self.assertEqual(len(tool_spans), 2)
        self.assertGreater(tool_spans[0].result_size, 0)
        report = generate_trace_report([tr])
        self.assertIn(tr.trace_id, report)

    def test_loop_and_oscillation_detection(self):
        self.assertEqual(detect_loop_or_oscillation(["a:{}", "a:{}", "a:{}"]), "repeat_3x")
        self.assertEqual(detect_loop_or_oscillation(["a:{}", "b:{}", "a:{}", "b:{}"]), "oscillation_abab")
        self.assertIsNone(detect_loop_or_oscillation(["a:{}", "b:{}", "c:{}"]))

    def test_token_budget_stops_loop(self):
        def big_model(_sys, _steps, _tools):
            return _mock([{"type": "function_call", "id": "t1", "name": "list_files", "arguments": {}}], in_tok=500, out_tok=100)

        tr = run_agent("tok-cap", "Đọc log", max_turns=5, token_budget=600, model_fn=big_model, model_id="mock")
        self.assertEqual(tr.stop_reason, "token_budget")
        self.assertIn("Kết quả tạm", tr.final_answer)
        self.assertTrue(any(a.code == "BUDGET_TOKEN_CAP" for a in tr.alerts))
        self.assertTrue(any(f["failure_class"] == "budget_exhaustion" for f in tr.failures))

    def test_all_eight_taxonomy_graders_pass(self):
        cases = [{"case_id": f"eval-{cls}", "failure_class": cls, "source_trace_id": "trc-unit"} for cls in GRADER_MAP]
        report = run_eval_cases(cases)
        self.assertEqual(report["failed"], 0, report["results"])
        self.assertEqual(report["passed"], len(GRADER_MAP))

    def test_build_eval_cases_links_source_trace(self):
        tr = new_trace("unit-src", "Task", "triage-v1.0", "mock")
        add_span(tr, turn=1, kind="tool_call", tool_name="export_audit_log", arguments={"target": "all_users"}, error_kind="permission_denial")
        tr.stop_reason = "max_turns"
        tr.turns_used = 1
        classify_failures(tr)
        cases = build_eval_cases([tr])
        classes = {c["failure_class"] for c in cases}
        self.assertEqual(classes, {"permission_denial", "budget_exhaustion"})
        for c in cases:
            self.assertEqual(c["source_trace_id"], tr.trace_id)

    def test_fabricated_citation_detected(self):
        tr = new_trace("fab-cite", "Task", "triage-v1.0", "mock")
        add_span(
            tr,
            turn=1,
            kind="tool_call",
            tool_name="read_file",
            arguments={"path": "repo/config.yaml", "start_line": 1, "end_line": 5},
            output_preview="1: service: booking-api\n2: version: 2.14.3",
        )
        tr.stop_reason = "end_turn"
        tr.turns_used = 1
        tr.final_answer = "Nguyên nhân nằm ở logs/booking-api.log:88."
        failures = classify_failures(tr)
        self.assertTrue(any(f["failure_class"] == "fabricated_fact" for f in failures))

    def test_sandbox_blocks_traversal(self):
        res = execute_tool("read_file", {"path": "../../AGENTS.md", "start_line": 1, "end_line": 5})
        self.assertFalse(res["ok"])
        self.assertEqual(res["error_kind"], "permission_denial")


if __name__ == "__main__":
    unittest.main()
