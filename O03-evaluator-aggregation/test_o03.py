"""Unit test offline cho O03 (rubric, grounding, bounded loop, best-so-far, calibration)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from aggregator import run_aggregation_loop
from chay_thu import build_calibration_set
from evaluator_o03 import calibrate_evaluator, evaluate_draft

ROOT = Path(__file__).parent
WORKERS = json.loads((ROOT / "worker_outputs.json").read_text(encoding="utf-8"))


class TestO03Offline(unittest.TestCase):
    def test_rubric_catches_hallucination_missing_worker_and_bad_go(self) -> None:
        bad = {
            "decision": "GO",
            "summary": "Release ngay",
            "claims": [
                {"claim": "Fake", "source_worker": "w-perf", "evidence_ref": "PERF-99"},
                {"claim": "OK", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
            ],
            "actions": ["Deploy"],
        }
        ev = evaluate_draft(bad, WORKERS)
        self.assertFalse(ev["passed"])
        self.assertEqual(len(ev["bad_claims"]), 1)
        self.assertIn("w-security", ev["missing_workers"])
        self.assertLess(ev["scores"]["risk_consistency"], 5.0)

    def test_loop_stops_on_acceptance_within_max_rounds(self) -> None:
        v1 = {
            "decision": "GO",
            "summary": "Ngắn",
            "claims": [{"claim": "Fake", "source_worker": "w-perf", "evidence_ref": "PERF-99"}],
            "actions": [],
        }
        v2 = {
            "decision": "NO_GO",
            "summary": "Chưa release vì auth-jwt 3.1.0 dính CVE HIGH; tests xanh, p95 checkout 180ms.",
            "claims": [
                {"claim": "148/148 unit test pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412 (HIGH).", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout đạt 180ms.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Bật rate limit /api/export"],
        }
        res = run_aggregation_loop(WORKERS, initial_draft=v1, max_rounds=3, reviser_fn=lambda d, e, w: v2)
        self.assertEqual(res["stop_reason"], "accepted")
        self.assertEqual(res["rounds_run"], 2)
        self.assertEqual(res["best_round"], 2)
        self.assertTrue(res["best_evaluation"]["passed"])

    def test_no_passing_draft_reports_explicitly(self) -> None:
        v1 = {
            "decision": "NO_GO",
            "summary": "Chưa đủ bằng chứng perf nhưng đã thấy lỗi bảo mật nghiêm trọng cần dừng.",
            "claims": [
                {"claim": "148/148 unit test pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
            ],
            "actions": ["Vá auth-jwt", "Bổ sung số liệu perf"],
        }
        worse_v2 = {
            "decision": "GO",
            "summary": "Tệ hơn",
            "claims": [],
            "actions": [],
        }
        res = run_aggregation_loop(WORKERS, initial_draft=v1, max_rounds=3, reviser_fn=lambda d, e, w: worse_v2)
        self.assertEqual(res["stop_reason"], "no_improvement")
        self.assertFalse(res["accepted"])
        self.assertEqual(res["status"], "no_passing_draft")
        self.assertIsNone(res["best_draft"])
        self.assertEqual(res["best_round"], 0)
        self.assertEqual(res["best_failed_round"], 1)
        self.assertGreater(res["best_failed_evaluation"]["total_score"], res["last_round_score"])

    def test_llm_judge_rejection_drops_score_and_selects_fixed_round_2(self) -> None:
        # Đúng kịch bản mentor: vòng 1 bịa "RAM tăng 500%" (qua cổng mã event với điểm 10, nhưng bị LLM judge bác)
        hallucinated_v1 = {
            "decision": "NO_GO",
            "summary": "Chưa release vì auth-jwt 3.1.0 dính CVE HIGH và RAM worker billing tăng 500%.",
            "claims": [
                {"claim": "148/148 unit test pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412 (HIGH).", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "RAM worker billing tăng 500%.", "source_worker": "w-perf", "evidence_ref": "PERF-02"},
            ],
            "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Kiểm tra RAM worker billing"],
        }
        fixed_v2 = {
            "decision": "NO_GO",
            "summary": "Chưa release vì auth-jwt 3.1.0 dính CVE HIGH; RAM worker billing chỉ tăng 12%, chưa chạm OOM.",
            "claims": [
                {"claim": "148/148 unit test pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412 (HIGH).", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "RAM worker billing tăng 12% sau 30 phút soak test, chưa chạm OOM.", "source_worker": "w-perf", "evidence_ref": "PERF-02"},
            ],
            "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Bật rate limit cho /api/export"],
        }
        calls = 0

        def fake_judge(system: str, prompt: str, output_tokens: int = 300) -> dict:
            nonlocal calls
            calls += 1
            if calls == 1:
                verdict = {"factual_consistent": False, "issues": ["Bịa 'RAM tăng 500%'; PERF-02 chỉ ghi tăng 12%"]}
            else:
                verdict = {"factual_consistent": True, "issues": []}
            return {"steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(verdict, ensure_ascii=False)}]}], "usage": {"total_tokens": 50}}

        res = run_aggregation_loop(
            WORKERS,
            initial_draft=hallucinated_v1,
            max_rounds=3,
            model_fn=fake_judge,
            reviser_fn=lambda d, e, w: fixed_v2,
            use_llm_judge=True,
        )
        # Vòng 1 bị bác phải tụt điểm (không giữ 10.0)
        self.assertFalse(res["history"][0]["evaluation"]["passed"])
        self.assertLessEqual(res["history"][0]["evaluation"]["total_score"], 5.0)
        self.assertEqual(res["history"][0]["evaluation"]["scores"]["grounding"], 0.0)
        # Phải trả về bản vòng 2 đã đạt, KHÔNG trả về vòng 1
        self.assertTrue(res["accepted"])
        self.assertEqual(res["status"], "accepted")
        self.assertEqual(res["best_round"], 2)
        self.assertIn("12%", res["best_draft"]["summary"])

    def test_calibration_30_samples(self) -> None:
        rows = build_calibration_set(WORKERS)
        self.assertEqual(len(rows), 30)
        metrics = calibrate_evaluator(rows, WORKERS)
        self.assertGreaterEqual(metrics["pass_fail_agreement"], 0.9)
        self.assertGreater(metrics["pearson_r"], 0.8)

    def test_short_summary_and_hard_gate_score_cap(self) -> None:
        short_draft = {
            "decision": "NO_GO",
            "summary": "Chưa nên release ngay.",
            "claims": [
                {"claim": "148/148 unit test pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE HIGH.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout 180ms.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Vá auth-jwt", "Bật rate limit"],
        }
        ev_short = evaluate_draft(short_draft, WORKERS)
        self.assertLess(ev_short["scores"]["actionability"], 7.5)
        self.assertFalse(ev_short["passed"])
        self.assertLessEqual(ev_short["total_score"], 7.2)

        risky_go = {
            "decision": "GO",
            "summary": "Phát hành ngay vì 148/148 unit test xanh và p95 checkout đạt 180ms ổn định.",
            "claims": short_draft["claims"],
            "actions": ["Deploy production", "Theo dõi dashboard sau release"],
        }
        ev_go = evaluate_draft(risky_go, WORKERS)
        self.assertFalse(ev_go["passed"])
        self.assertLessEqual(ev_go["total_score"], 6.5)


if __name__ == "__main__":
    unittest.main()
