"""Unit test offline cho W02 — kiểm chứng 100% logic cải tiến trước khi chạy live API."""
from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from gemini import ModelError, get_pricing_info
from workflow import (
    MAX_EVAL_ITERATIONS,
    are_findings_duplicate,
    evaluate_rubric,
    fan_in_judge,
    fan_in_merge,
    fan_in_vote,
    grade_against_ground_truth,
    reconcile_findings,
    run_llm_judge,
    run_parallel_evaluator,
    run_parallel_sectioning,
    run_single_pass,
    run_voting_security,
    summarize_quality_vs_cost,
    summarize_variance,
    validate_findings_output,
)

SAMPLE_PR = {
    "id": "PR-TEST",
    "title": "API đặt phòng mẫu",
    "diff_summary": "Endpoint tạo booking",
    "min_per_dim": 2,
    "code": (
        "def create_booking(request, db, current_user):\n"
        "    room_id = request.json['room_id']\n"
        "    existing = db.query('SELECT id FROM bookings WHERE room_id = ' + str(room_id))\n"
        "    if len(existing) > 0:\n"
        "        return {'error': 'Room busy'}, 409\n"
        "    db.execute('INSERT INTO bookings(room_id, user_id) VALUES (?, ?)', [room_id, current_user.id])\n"
        "    return {'status': 'confirmed'}, 201"
    ),
    "planted_defects": [
        {"id": "test_race_condition", "dimension": "test", "keywords": ["race", "đồng thời", "trùng"]},
        {"id": "test_invalid_input", "dimension": "test", "keywords": ["invalid", "thiếu", "400"]},
        {"id": "sec_sql_injection", "dimension": "security", "keywords": ["sql injection", "nối chuỗi", "parameterized"]},
        {"id": "sec_validation", "dimension": "security", "keywords": ["validate", "validation", "đầu vào"]},
    ],
}


def _mock_response(
    findings: list[dict],
    in_tok: int = 200,
    out_tok: int = 120,
    api_s: float = 1.2,
    wait_s: float = 0.0,
) -> dict:
    return {
        "outputs": [{"type": "text", "text": json.dumps({"findings": findings}, ensure_ascii=False)}],
        "usage": {
            "total_input_tokens": in_tok,
            "total_output_tokens": out_tok,
            "total_cached_tokens": 0,
            "total_tokens": in_tok + out_tok,
        },
        "_api_latency_s": api_s,
        "_wait_s": wait_s,
        "_latency_s": api_s + wait_s,
        "_attempts": 1,
    }


class TestW02Workflow(unittest.TestCase):
    def test_input_gate_stops_and_writes_dlq(self):
        with tempfile.TemporaryDirectory() as td:
            dlq = Path(td) / "dlq.jsonl"
            called = False

            def boom(**kwargs):
                nonlocal called
                called = True
                return {}

            res = run_single_pass({"id": "BAD", "title": "", "code": ""}, caller=boom, dlq_path=dlq)
            self.assertEqual(res.status, "stopped_input_gate")
            self.assertFalse(called)
            entry = json.loads(dlq.read_text(encoding="utf-8").strip())
            self.assertEqual(entry["stage"], "input_gate")

    def test_hallucination_guard_drops_fabricated_citations(self):
        raw = {
            "findings": [
                {
                    "category": "security",
                    "severity": "critical",
                    "title": "SQL Injection",
                    "detail": "Nối chuỗi trực tiếp vào truy vấn SQL",
                    "suggestion": "Dùng parameterized query thay vì nối chuỗi",
                    "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                },
                {
                    "category": "security",
                    "severity": "high",
                    "title": "Fake issue",
                    "detail": "Bịa hàm không có trong code",
                    "suggestion": "Xóa hàm giả không tồn tại",
                    "citations": ["def nonexistent_secret_backdoor():"],
                },
            ]
        }
        kept, dropped = validate_findings_output(raw, SAMPLE_PR["code"])
        self.assertEqual(len(kept), 1)
        self.assertEqual(len(dropped), 1)
        self.assertIn("citation", dropped[0]["reason"])

    def test_semantic_citation_dedup_in_merge_and_vote(self):
        f1 = {
            "category": "security",
            "severity": "medium",
            "title": "Lỗ hổng SQL Injection",
            "detail": "Nối chuỗi room_id vào câu SELECT",
            "suggestion": "Dùng parameterized query",
            "citations": ["db.query('SELECT id FROM bookings WHERE room_id = ' + str(room_id))"],
        }
        f2 = {
            "category": "security",
            "severity": "critical",
            "title": "Truy vấn SQL nối chuỗi không an toàn",
            "detail": "Ghép trực tiếp biến room_id vào câu lệnh SQL",
            "suggestion": "Chuyển sang prepared statement với tham số bind",
            "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
        }
        self.assertTrue(are_findings_duplicate(f1, f2))
        merged = fan_in_merge([[f1], [f2]])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["severity"], "critical")
        self.assertIn("prepared statement", merged[0]["suggestion"])

        voted = fan_in_vote([[f1], [f2], []], min_votes=2)
        self.assertEqual(len(voted), 1)
        self.assertEqual(voted[0]["votes"], 2)

    def test_rubric_penalizes_shallow_suggestions_and_scales_with_min_per_dim(self):
        shallow = [
            {
                "category": "test",
                "severity": "high",
                "title": "Thiếu test 1",
                "detail": "Chưa ổn",
                "suggestion": "Cần xem lại thêm",
                "citations": ["if len(existing) > 0:"],
            },
            {
                "category": "test",
                "severity": "medium",
                "title": "Thiếu test 2",
                "detail": "Chưa kỹ",
                "suggestion": "Sửa lại cho tốt hơn",
                "citations": ["room_id = request.json['room_id']"],
            },
            {
                "category": "security",
                "severity": "critical",
                "title": "Lỗ hổng SQL injection",
                "detail": "Nối chuỗi",
                "suggestion": "Dùng parameterized query ngay",
                "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
            },
            {
                "category": "security",
                "severity": "high",
                "title": "Thiếu validate",
                "detail": "Thiếu kiểm tra",
                "suggestion": "Validate schema JSON và trả HTTP 400",
                "citations": ["room_id = request.json['room_id']"],
            },
        ]
        r2 = evaluate_rubric(shallow, SAMPLE_PR["code"], min_per_dim=2)
        self.assertLess(r2["actionable_rate"], 1.0)
        self.assertTrue(any("suggestion kỹ thuật" in fb for fb in r2["feedback"]))

        r3 = evaluate_rubric(shallow, SAMPLE_PR["code"], min_per_dim=3)
        self.assertFalse(r3["passed"])
        self.assertTrue(any("2/3" in fb for fb in r3["feedback"]))

    def test_parallel_sectioning_tracks_api_vs_wait_latency(self):
        lock = threading.Lock()
        seen = []

        def fake_caller(*, system, prompt, timeout):
            with lock:
                if "CHỈ phân tích khoảng trống kiểm thử" in prompt:
                    seen.append("test")
                    return _mock_response(
                        [
                            {
                                "category": "test",
                                "severity": "high",
                                "title": "Thiếu test race condition đồng thời",
                                "detail": "Đặt trùng",
                                "suggestion": "Viết integration test gửi 2 request song song",
                                "citations": ["if len(existing) > 0:"],
                            }
                        ],
                        api_s=1.5,
                        wait_s=0.0,
                    )
                seen.append("security")
                return _mock_response(
                    [
                        {
                            "category": "security",
                            "severity": "critical",
                            "title": "SQL Injection nối chuỗi",
                            "detail": "Nối chuỗi",
                            "suggestion": "Dùng parameterized query",
                            "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                        }
                    ],
                    api_s=2.0,
                    wait_s=4.2,
                )

        with tempfile.TemporaryDirectory() as td:
            res = run_parallel_sectioning(SAMPLE_PR, caller=fake_caller, dlq_path=Path(td) / "dlq.jsonl")
            self.assertEqual(sorted(seen), ["security", "test"])
            self.assertEqual(res.api_latency_s, 3.5)
            self.assertEqual(res.wait_s, 4.2)
            self.assertEqual(res.effective_parallel_latency_s, 2.0)

    def test_voting_security_workflow(self):
        call_n = 0
        lock = threading.Lock()

        def fake_caller(*, system, prompt, timeout):
            nonlocal call_n
            with lock:
                call_n += 1
                idx = call_n
            findings = [
                {
                    "category": "security",
                    "severity": "critical",
                    "title": "SQL Injection room_id" if idx != 2 else "Lỗi nối chuỗi SQL ở room_id",
                    "detail": "nối chuỗi SQL trực tiếp",
                    "suggestion": "Dùng parameterized query",
                    "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                }
            ]
            if idx == 1:
                findings.append(
                    {
                        "category": "security",
                        "severity": "low",
                        "title": "Nhận xét ngẫu nhiên 1 lần",
                        "detail": "không có đồng thuận",
                        "suggestion": "Test ghi chú lẻ tẻ",
                        "citations": ["return {'status': 'confirmed'}, 201"],
                    }
                )
            return _mock_response(findings, in_tok=150, out_tok=80)

        res = run_voting_security(SAMPLE_PR, samples=3, min_votes=2, caller=fake_caller)
        self.assertEqual(len(res.findings), 1)
        self.assertEqual(res.findings[0]["votes"], 3)

    def test_evaluator_stops_early_when_rubric_passes(self):
        def fake_caller(*, system, prompt, timeout):
            if "CHỈ phân tích khoảng trống kiểm thử" in prompt:
                return _mock_response(
                    [
                        {
                            "category": "test",
                            "severity": "high",
                            "title": "Thiếu test race condition",
                            "detail": "đặt trùng đồng thời",
                            "suggestion": "Viết test gửi 2 request song song trả HTTP 409",
                            "citations": ["if len(existing) > 0:"],
                        },
                        {
                            "category": "test",
                            "severity": "medium",
                            "title": "Thiếu test input invalid",
                            "detail": "thiếu room_id",
                            "suggestion": "Viết test payload thiếu room_id trả HTTP 400",
                            "citations": ["room_id = request.json['room_id']"],
                        },
                    ]
                )
            if "CHỈ phân tích lỗ hổng bảo mật" in prompt:
                return _mock_response(
                    [
                        {
                            "category": "security",
                            "severity": "critical",
                            "title": "SQL Injection",
                            "detail": "nối chuỗi SQL",
                            "suggestion": "Dùng prepared statement ngay",
                            "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                        },
                        {
                            "category": "security",
                            "severity": "high",
                            "title": "Thiếu validation đầu vào",
                            "detail": "chưa kiểm tra kiểu dữ liệu",
                            "suggestion": "Validate schema JSON cho room_id là số nguyên dương",
                            "citations": ["room_id = request.json['room_id']"],
                        },
                    ]
                )
            raise AssertionError("Refiner không được gọi khi bản đầu đã đạt rubric!")

        with tempfile.TemporaryDirectory() as td:
            res = run_parallel_evaluator(SAMPLE_PR, caller=fake_caller, dlq_path=Path(td) / "dlq.jsonl")
            self.assertEqual(res.status, "passed_evaluator")
            self.assertEqual(res.iterations_used, 1)

    def test_evaluator_refines_weak_draft_and_improves(self):
        def fake_caller(*, system, prompt, timeout):
            if "Refiner" in prompt:
                return _mock_response(
                    [
                        {
                            "category": "test",
                            "severity": "high",
                            "title": "Thiếu test race condition",
                            "detail": "đặt trùng đồng thời",
                            "suggestion": "Viết test gửi 2 request song song assert 409",
                            "citations": ["if len(existing) > 0:"],
                        },
                        {
                            "category": "test",
                            "severity": "medium",
                            "title": "Thiếu test payload invalid",
                            "detail": "thiếu room_id",
                            "suggestion": "Viết test payload rỗng trả HTTP 400",
                            "citations": ["room_id = request.json['room_id']"],
                        },
                        {
                            "category": "security",
                            "severity": "high",
                            "title": "Thiếu validation đầu vào",
                            "detail": "không validate room_id",
                            "suggestion": "Validate schema JSON đầu vào",
                            "citations": ["room_id = request.json['room_id']"],
                        },
                    ]
                )
            return _mock_response(
                [
                    {
                        "category": "security",
                        "severity": "critical",
                        "title": "SQL Injection",
                        "detail": "nối chuỗi SQL",
                        "suggestion": "Dùng parameterized query ngay",
                        "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                    }
                ]
            )

        with tempfile.TemporaryDirectory() as td:
            base = run_single_pass(SAMPLE_PR, caller=fake_caller, dlq_path=Path(td) / "dlq.jsonl")
            self.assertFalse(base.rubric["passed"])
            refined = run_parallel_evaluator(
                SAMPLE_PR,
                base_result=base,
                mode_name="single_then_evaluator",
                caller=fake_caller,
                dlq_path=Path(td) / "dlq.jsonl",
            )
            self.assertEqual(refined.status, "passed_evaluator")
            self.assertEqual(refined.iterations_used, 1)
            self.assertGreater(refined.quality["composite_quality"], base.quality["composite_quality"])

    def test_evaluator_caps_iterations_and_writes_dlq(self):
        refiner_calls = 0

        def weak_caller(*, system, prompt, timeout):
            nonlocal refiner_calls
            if "Refiner" in prompt:
                refiner_calls += 1
                return _mock_response([])
            return _mock_response(
                [
                    {
                        "category": "security",
                        "severity": "critical",
                        "title": "SQL Injection",
                        "detail": "nối chuỗi",
                        "suggestion": "Dùng parameterized query",
                        "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                    }
                ]
            )

        with tempfile.TemporaryDirectory() as td:
            dlq = Path(td) / "dlq.jsonl"
            res = run_parallel_evaluator(SAMPLE_PR, caller=weak_caller, max_iterations=MAX_EVAL_ITERATIONS, dlq_path=dlq)
            self.assertEqual(res.status, "max_iterations_reached")
            self.assertEqual(refiner_calls, MAX_EVAL_ITERATIONS)
            self.assertTrue(dlq.exists())

    def test_partial_branch_failure_degrades_gracefully(self):
        def partial_caller(*, system, prompt, timeout):
            if "CHỈ phân tích lỗ hổng bảo mật" in prompt:
                raise ModelError("HTTP 503 tạm thời", transient=True, status_code=503)
            return _mock_response(
                [
                    {
                        "category": "test",
                        "severity": "high",
                        "title": "Thiếu test race condition",
                        "detail": "đặt trùng",
                        "suggestion": "Thêm test đồng thời assert 409",
                        "citations": ["if len(existing) > 0:"],
                    }
                ]
            )

        with tempfile.TemporaryDirectory() as td:
            res = run_parallel_sectioning(SAMPLE_PR, caller=partial_caller, dlq_path=Path(td) / "dlq.jsonl")
            self.assertEqual(res.status, "completed_partial")
            self.assertEqual(len(res.findings), 1)

    def test_llm_judge_and_cost_per_defect_metrics(self):
        judge_resp = {
            "outputs": [
                {
                    "type": "text",
                    "text": json.dumps(
                        {
                            "test_depth": 4,
                            "security_depth": 5,
                            "actionability": 4,
                            "overall": 4.3,
                            "shallow_findings": [],
                            "rationale": "Cụ thể và sát mã nguồn.",
                        },
                        ensure_ascii=False,
                    ),
                }
            ],
            "usage": {"total_input_tokens": 200, "total_output_tokens": 50, "total_tokens": 250},
        }
        res_j = run_llm_judge(SAMPLE_PR, [], caller=lambda **kw: judge_resp)
        self.assertEqual(res_j["status"], "ok")
        self.assertEqual(res_j["overall"], 4.3)

        r1 = run_single_pass(
            SAMPLE_PR,
            caller=lambda **kw: _mock_response(
                [
                    {
                        "category": "security",
                        "severity": "critical",
                        "title": "SQL Injection",
                        "detail": "nối chuỗi SQL",
                        "suggestion": "Dùng parameterized query",
                        "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                    }
                ],
                in_tok=300,
                out_tok=100,
            ),
            dlq_path=None,
        )
        self.assertEqual(r1.quality["precision_estimate"], 1.0)
        self.assertIsNotNone(r1.quality["cost_per_defect_usd"])
        summary = summarize_quality_vs_cost([r1])
        self.assertIn("cost_per_defect_usd", summary[0])
        self.assertIn("avg_effective_parallel_s", summary[0])

    def test_one_to_one_grader_prevents_single_broad_finding_inflation(self):
        broad_only = [
            {
                "category": "security",
                "severity": "critical",
                "title": "SQL Injection và thiếu validate đầu vào",
                "detail": "Nối chuỗi SQL và không validate room_id",
                "suggestion": "Dùng parameterized query và validate schema JSON",
                "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
            }
        ]
        rub = evaluate_rubric(broad_only, SAMPLE_PR["code"])
        q = grade_against_ground_truth(broad_only, SAMPLE_PR, rub)
        # Chỉ 1 finding nên chỉ được ghép tối đa 1 defect (không được thổi lên 2).
        self.assertEqual(q["matched_count"], 1)

    def test_voting_security_evaluates_security_dimension_only(self):
        def fake_caller(*, system, prompt, timeout):
            return _mock_response(
                [
                    {
                        "category": "security",
                        "severity": "critical",
                        "title": "SQL Injection",
                        "detail": "Nối chuỗi SQL",
                        "suggestion": "Dùng parameterized query cho room_id",
                        "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                    },
                    {
                        "category": "security",
                        "severity": "high",
                        "title": "Thiếu kiểm tra đầu vào",
                        "detail": "Không validate kiểu dữ liệu",
                        "suggestion": "Validate schema JSON và trả HTTP 400",
                        "citations": ["room_id = request.json['room_id']"],
                    },
                ]
            )

        res = run_voting_security(SAMPLE_PR, samples=3, min_votes=2, caller=fake_caller)
        self.assertEqual(res.quality["dimensions"], ["security"])
        self.assertEqual(res.quality["defect_recall"], 1.0)
        self.assertTrue(res.rubric["passed"])

    def test_llm_judge_gate_triggers_refiner_even_when_rule_rubric_passes(self):
        judge_calls = 0
        refiner_calls = 0

        def fake_caller(*, system, prompt, timeout):
            nonlocal judge_calls, refiner_calls
            if "LLM-as-a-Judge" in prompt:
                judge_calls += 1
                overall = 3.5 if judge_calls == 1 else 4.8
                shallow = ["Thiếu chi tiết test"] if judge_calls == 1 else []
                return {
                    "outputs": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "test_depth": 3 if judge_calls == 1 else 5,
                                    "security_depth": 5,
                                    "actionability": 4 if judge_calls == 1 else 5,
                                    "overall": overall,
                                    "shallow_findings": shallow,
                                    "rationale": "Cần sâu hơn ở vòng 1.",
                                },
                                ensure_ascii=False,
                            ),
                        }
                    ],
                    "usage": {"total_input_tokens": 100, "total_output_tokens": 50, "total_tokens": 150},
                }
            if "Refiner" in prompt:
                refiner_calls += 1
                return _mock_response(
                    [
                        {
                            "category": "test",
                            "severity": "high",
                            "title": "Thiếu test race condition chi tiết",
                            "detail": "Đặt trùng đồng thời",
                            "suggestion": "Viết test 2 thread đồng thời assert HTTP 409",
                            "citations": ["if len(existing) > 0:"],
                        }
                    ]
                )
            if "CHỈ phân tích khoảng trống kiểm thử" in prompt:
                return _mock_response(
                    [
                        {
                            "category": "test",
                            "severity": "high",
                            "title": "Thiếu test race condition",
                            "detail": "Đặt trùng",
                            "suggestion": "Viết test đồng thời assert 409",
                            "citations": ["if len(existing) > 0:"],
                        },
                        {
                            "category": "test",
                            "severity": "medium",
                            "title": "Thiếu test payload invalid",
                            "detail": "Thiếu room_id",
                            "suggestion": "Viết test payload rỗng trả 400",
                            "citations": ["room_id = request.json['room_id']"],
                        },
                    ]
                )
            return _mock_response(
                [
                    {
                        "category": "security",
                        "severity": "critical",
                        "title": "SQL Injection",
                        "detail": "Nối chuỗi SQL",
                        "suggestion": "Dùng parameterized query",
                        "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                    },
                    {
                        "category": "security",
                        "severity": "high",
                        "title": "Thiếu validate đầu vào",
                        "detail": "Không validate",
                        "suggestion": "Validate schema JSON trả 400",
                        "citations": ["room_id = request.json['room_id']"],
                    },
                ]
            )

        with tempfile.TemporaryDirectory() as td:
            res = run_parallel_evaluator(
                SAMPLE_PR,
                caller=fake_caller,
                use_llm_judge_gate=True,
                judge_min_overall=4.5,
                dlq_path=Path(td) / "dlq.jsonl",
            )
            self.assertEqual(res.status, "passed_evaluator")
            self.assertEqual(refiner_calls, 1)
            self.assertEqual(judge_calls, 2)

    def test_pricing_info_env_override_and_variance_stats(self):
        import os

        old_in = os.environ.get("GEMINI_INPUT_PRICE_PER_1M")
        old_out = os.environ.get("GEMINI_OUTPUT_PRICE_PER_1M")
        try:
            os.environ["GEMINI_INPUT_PRICE_PER_1M"] = "0.25"
            os.environ["GEMINI_OUTPUT_PRICE_PER_1M"] = "1.00"
            info = get_pricing_info("custom-model")
            self.assertEqual(info["pricing_source"], "env_override")
            self.assertEqual(info["input_usd_per_1m"], 0.25)
        finally:
            if old_in is None:
                os.environ.pop("GEMINI_INPUT_PRICE_PER_1M", None)
            else:
                os.environ["GEMINI_INPUT_PRICE_PER_1M"] = old_in
            if old_out is None:
                os.environ.pop("GEMINI_OUTPUT_PRICE_PER_1M", None)
            else:
                os.environ["GEMINI_OUTPUT_PRICE_PER_1M"] = old_out

        r1 = run_single_pass(SAMPLE_PR, caller=lambda **kw: _mock_response([{"category": "security", "severity": "critical", "title": "SQL Injection", "detail": "nối chuỗi SQL", "suggestion": "Dùng parameterized query", "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"]}], in_tok=100, out_tok=50), dlq_path=None)
        r2 = run_single_pass(SAMPLE_PR, caller=lambda **kw: _mock_response([{"category": "security", "severity": "critical", "title": "SQL Injection", "detail": "nối chuỗi SQL", "suggestion": "Dùng parameterized query", "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"]}], in_tok=200, out_tok=100), dlq_path=None)
        stats = summarize_variance([r1, r2])
        self.assertEqual(len(stats), 1)
        self.assertEqual(stats[0]["trials"], 2)
        self.assertGreater(stats[0]["tokens_std"], 0.0)

    def _finding(self, cat, title, cit, sev="high", detail="chi tiết", sug="Viết test assert HTTP 409", fid="X1"):
        return {"id": fid, "category": cat, "severity": sev, "title": title, "detail": detail, "suggestion": sug, "citations": [cit]}

    def test_each_branch_has_own_timeout(self):
        release = threading.Event()
        seen = {}

        def caller(*, system, prompt, timeout):
            if "CHỈ phân tích lỗ hổng bảo mật" in prompt:
                seen["security"] = timeout
                release.wait(5)  # nhánh treo, phớt lờ timeout
                return _mock_response([])
            seen["test"] = timeout
            return _mock_response([self._finding("test", "Thiếu test race condition", "if len(existing) > 0:")])

        t0 = time.monotonic()
        try:
            res = run_parallel_sectioning(
                SAMPLE_PR, caller=caller, dlq_path=None, branch_timeouts={"test_review": 30.0, "security_review": 0.2}
            )
        finally:
            release.set()
        self.assertLess(time.monotonic() - t0, 2.0)
        self.assertEqual(res.status, "completed_partial")
        self.assertEqual(len(res.findings), 1)
        by = {t.branch: t.status for t in res.traces}
        self.assertEqual(by, {"test_review": "ok", "security_review": "timeout"})
        self.assertGreater(seen["test"], seen["security"])

    def test_reconcile_links_branches_and_resolves_severity_conflict(self):
        cit = "SELECT id FROM bookings WHERE room_id = ' + str(room_id)"
        sec = self._finding("security", "SQL Injection", cit, sev="critical", detail="nối chuỗi", fid="S1")
        sec2 = self._finding("security", "Thiếu kiểm tra current_user", "current_user.id])", fid="S1")
        gap = self._finding("test", "Thiếu test cho room_id lạ", cit, sev="medium", fid="T1")
        out, rec = reconcile_findings([sec, sec2, gap])
        by_title = {f["title"]: f for f in out}
        self.assertEqual(len({f["id"] for f in out}), 3)
        self.assertEqual(by_title["Thiếu test cho room_id lạ"]["severity"], "critical")
        self.assertEqual(by_title["SQL Injection"]["related_ids"], ["T1"])
        self.assertEqual(rec["severity_conflicts"][0]["from"], "medium")
        self.assertEqual([u["title"] for u in rec["untested_security_risks"]], ["Thiếu kiểm tra current_user"])
        self.assertEqual(gap["severity"], "medium")  # không sửa dữ liệu đầu vào

    def test_reconcile_drops_only_true_cross_branch_duplicate(self):
        cit = "SELECT id FROM bookings WHERE room_id = ' + str(room_id)"
        sec = self._finding("security", "SQL Injection ở room_id", cit, sug="Dùng parameterized query", fid="S1")
        dup = self._finding("test", "SQL Injection ở room_id", cit, sug="Dùng parameterized query", fid="T1")
        other = self._finding("test", "Không xử lý ngoại lệ cổng thanh toán", cit, detail="gateway lỗi thì crash", sug="Bọc try-except", fid="T2")
        out, rec = reconcile_findings([sec, dup, other])
        self.assertEqual(sorted(f["id"] for f in out), ["S1", "T2"])
        self.assertEqual(rec["cross_branch_duplicates"][0]["duplicate_of"], "S1")

    def test_grader_agrees_with_labels(self):
        root = Path(__file__).parent
        prs = {p["id"]: p for p in json.loads((root / "changes.json").read_text(encoding="utf-8"))}
        for row in json.loads((root / "grader-labels.json").read_text(encoding="utf-8")):
            got = grade_against_ground_truth([row["finding"]], prs[row["pr_id"]], {})["matched_defects"]
            self.assertEqual(got, row["expected"], row["finding"]["title"])

    def test_invalid_or_failed_judge_is_not_counted_as_approval(self):
        cits = ["if len(existing) > 0:", "room_id = request.json['room_id']"]
        good = [
            self._finding("test", "Thiếu test race", cits[0]),
            self._finding("test", "Thiếu test payload rỗng", cits[1]),
            self._finding("security", "SQL Injection", "SELECT id FROM bookings"),
            self._finding("security", "Thiếu validate", "INSERT INTO bookings"),
        ]
        for judge in ("high", None, ModelError("HTTP 503", transient=True)):

            def caller(*, system, prompt, timeout):
                if "LLM-as-a-Judge" in prompt:
                    if isinstance(judge, Exception):
                        raise judge
                    return {"outputs": [{"type": "text", "text": json.dumps({"overall": judge})}], "usage": {}}
                cat = "test" if "CHỈ phân tích khoảng trống kiểm thử" in prompt else "security"
                return _mock_response([f for f in good if f["category"] == cat])

            res = run_parallel_evaluator(SAMPLE_PR, caller=caller, use_llm_judge_gate=True, dlq_path=None)
            self.assertEqual(res.status, "passed_rubric_judge_unavailable")

    def test_voting_without_quorum_is_not_reported_as_clean(self):
        n = 0
        lock = threading.Lock()

        def caller(*, system, prompt, timeout):
            nonlocal n
            with lock:
                n += 1
                first = n == 1
            if first:
                return _mock_response([])
            raise ModelError("HTTP 503", transient=True)

        res = run_voting_security(SAMPLE_PR, caller=caller, dlq_path=None)
        self.assertEqual(res.status, "dlq_no_quorum")
        bad = run_voting_security({"id": "BAD", "title": "", "code": ""}, caller=caller, dlq_path=None)
        self.assertEqual(bad.status, "stopped_input_gate")

    def test_retry_budget_includes_backoff(self):
        import gemini
        from unittest import mock

        clock = {"t": 0.0}

        def hang(_req, timeout):
            clock["t"] += timeout
            raise TimeoutError("treo")

        with mock.patch.object(gemini.time, "monotonic", lambda: clock["t"]), mock.patch.object(
            gemini.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s)
        ), mock.patch.object(gemini, "_last_call", -100.0), mock.patch.object(
            gemini, "api_key", lambda: "dummy"
        ), mock.patch.object(gemini.urllib.request, "urlopen", hang):
            with self.assertRaises(ModelError):
                gemini.call_model("s", "p", timeout=45.0)
        self.assertLessEqual(clock["t"], 45.0)

    def test_price_table_matches_published_price(self):
        info = get_pricing_info("gemini-3.5-flash-lite")
        self.assertEqual((info["input_usd_per_1m"], info["output_usd_per_1m"]), (0.30, 2.50))


if __name__ == "__main__":
    unittest.main()
