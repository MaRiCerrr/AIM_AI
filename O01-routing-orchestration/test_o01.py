"""Unit test offline cho O01 (chạy trước khi gọi live Gemini API)."""
from __future__ import annotations

import json
import threading
import time
import unittest
from pathlib import Path

from evaluator import score_run
from orchestrator import Limits, run_orchestrator, should_use_direct_route, validate_plan, verify_synthesis_grounding
from router import load_subsystem_data, rule_route, run_simple_routing

ROOT = Path(__file__).parent
INCIDENTS = json.loads((ROOT / "incidents.json").read_text(encoding="utf-8"))


class TestO01Offline(unittest.TestCase):
    def test_validate_plan_enforces_hard_cap_and_no_self_spawn(self) -> None:
        raw = {
            "mode": "orchestrate",
            "justification": "Thử vượt trần và tự gọi chính mình",
            "subtasks": [
                {"subsystem": "orchestrator", "focus": "đệ quy"},
                {"subsystem": "unknown_svc", "focus": "sai tên"},
                {"subsystem": "auth", "focus": "kiểm tra SSO"},
                {"subsystem": "auth", "focus": "trùng lặp"},
                {"subsystem": "payments", "focus": "kiểm tra checkout"},
                {"subsystem": "database", "focus": "kiểm tra lock"},
                {"subsystem": "gateway", "focus": "vượt trần"},
            ],
        }
        plan, notes = validate_plan(raw, limits=Limits(max_workers=3))
        subs = [s["subsystem"] for s in plan["subtasks"]]
        self.assertEqual(subs, ["auth", "payments", "database"])
        self.assertTrue(any("orchestrator" in n for n in notes))
        self.assertTrue(any("unknown_svc" in n for n in notes))
        self.assertTrue(any("trùng lặp" in n for n in notes))
        self.assertTrue(any("MAX_WORKERS=3" in n for n in notes))

    def test_simple_routing_good_on_single_misses_multi(self) -> None:
        def stub_worker(sub: str, desc: str, data: dict) -> dict:
            ev = data["events"][1]
            return {
                "worker_id": f"route-w1-{sub}",
                "subsystem": sub,
                "status": "ok",
                "severity": "critical",
                "summary": ev["msg"],
                "findings": [{"claim": ev["msg"], "evidence_ref": ev["id"]}],
                "tokens": 120,
                "latency_s": 0.1,
                "error": None,
            }

        inc01 = INCIDENTS[0]
        r01 = run_simple_routing(inc01, worker_fn=stub_worker)
        s01 = score_run(inc01, r01)
        self.assertTrue(s01["passed"])
        self.assertEqual(s01["workers_spawned"], 1)

        inc03 = INCIDENTS[2]
        r03 = run_simple_routing(inc03, worker_fn=stub_worker)
        s03 = score_run(inc03, r03)
        self.assertFalse(s03["passed"])
        self.assertLess(s03["subsystem_recall"], 1.0)

    def test_rule_route_handles_ambiguous_fallback(self) -> None:
        inc04 = INCIDENTS[3]
        decision = rule_route(inc04)
        self.assertEqual(decision["subsystem"], "gateway")
        self.assertLess(decision["confidence"], 0.5)

    def test_concurrency_cap_and_context_isolation(self) -> None:
        lock = threading.Lock()
        active = 0
        peak = 0
        seen_payloads: dict[str, set[str]] = {}

        def planner(inc: dict) -> dict:
            return {
                "mode": "orchestrate",
                "justification": "Sự cố dây chuyền",
                "subtasks": [
                    {"subsystem": "gateway", "focus": "check 504"},
                    {"subsystem": "payments", "focus": "check pending"},
                    {"subsystem": "database", "focus": "check lock"},
                ],
            }

        def worker(st: dict, inc: dict, data_dir: Path, timeout_s: float, max_steps: int) -> dict:
            nonlocal active, peak
            data = load_subsystem_data(st["subsystem"], data_dir=data_dir)
            with lock:
                active += 1
                peak = max(peak, active)
                seen_payloads[st["subsystem"]] = {ev["id"] for ev in data["events"]}
            time.sleep(0.05)
            with lock:
                active -= 1
            ev = data["events"][1]
            return {
                "worker_id": st["worker_id"],
                "subsystem": st["subsystem"],
                "status": "ok",
                "severity": "critical",
                "summary": ev["msg"],
                "findings": [{"claim": ev["msg"], "evidence_ref": ev["id"]}],
                "tokens": 100,
                "latency_s": 0.05,
                "error": None,
            }

        def synth(inc: dict, ok_workers: list[dict], failed: list[dict]) -> dict:
            return {
                "root_cause": "Exclusive SHARE lock trên ledger_entries do migration không CONCURRENTLY",
                "impacted_subsystems": [w["subsystem"] for w in ok_workers],
                "claims": [
                    {
                        "claim": w["findings"][0]["claim"],
                        "source_worker": w["worker_id"],
                        "evidence_ref": w["findings"][0]["evidence_ref"],
                    }
                    for w in ok_workers
                ],
                "recommended_actions": ["Hủy PID 4412 và chạy lại migration với CONCURRENTLY"],
            }

        res = run_orchestrator(
            INCIDENTS[2],
            planner_fn=planner,
            worker_runner=worker,
            synth_fn=synth,
            limits=Limits(max_workers=3, max_concurrency=2),
        )
        self.assertLessEqual(res["peak_concurrency"], 2)
        self.assertLessEqual(peak, 2)
        self.assertTrue(res["grounding"]["grounding_ok"])
        # Kiểm tra cô lập ngữ cảnh: mỗi worker chỉ có mã event của chính subsystem mình
        self.assertTrue(all(eid.startswith("GW-") for eid in seen_payloads["gateway"]))
        self.assertTrue(all(eid.startswith("PAY-") for eid in seen_payloads["payments"]))
        self.assertTrue(all(eid.startswith("DB-") for eid in seen_payloads["database"]))

    def test_graceful_degradation_names_failed_subtask(self) -> None:
        def planner(inc: dict) -> dict:
            return {
                "mode": "orchestrate",
                "justification": "Test worker lỗi",
                "subtasks": [
                    {"subsystem": "auth", "focus": "check SSO"},
                    {"subsystem": "database", "focus": "check lock"},
                ],
            }

        def worker(st: dict, inc: dict, data_dir: Path, timeout_s: float, max_steps: int) -> dict:
            if st["subsystem"] == "auth":
                return {
                    "worker_id": st["worker_id"],
                    "subsystem": "auth",
                    "status": "failed",
                    "severity": "unknown",
                    "summary": "",
                    "findings": [],
                    "tokens": 0,
                    "latency_s": 0.01,
                    "error": "TimeoutError: auth log store unreachable",
                }
            return {
                "worker_id": st["worker_id"],
                "subsystem": "database",
                "status": "ok",
                "severity": "critical",
                "summary": "Lock trên ledger_entries",
                "findings": [{"claim": "SHARE lock PID 4412", "evidence_ref": "DB-02"}],
                "tokens": 110,
                "latency_s": 0.02,
                "error": None,
            }

        def synth(inc: dict, ok_workers: list[dict], failed: list[dict]) -> dict:
            self.assertEqual(len(failed), 1)
            self.assertEqual(failed[0]["subsystem"], "auth")
            return {
                "root_cause": "Lock trên ledger_entries; chưa kiểm tra được auth do timeout.",
                "impacted_subsystems": ["database"],
                "claims": [{"claim": "SHARE lock PID 4412", "source_worker": "w2-database", "evidence_ref": "DB-02"}],
                "recommended_actions": ["Xử lý lock DB", "Kiểm tra lại auth"],
            }

        res = run_orchestrator(INCIDENTS[3], planner_fn=planner, worker_runner=worker, synth_fn=synth)
        self.assertEqual(len(res["synthesis"]["failed_subtasks"]), 1)
        self.assertEqual(res["synthesis"]["failed_subtasks"][0]["subsystem"], "auth")
        self.assertTrue(res["grounding"]["grounding_ok"])

    def test_grounding_verifier_catches_hallucination(self) -> None:
        workers = [
            {
                "worker_id": "w1-database",
                "status": "ok",
                "findings": [{"claim": "Lock wait", "evidence_ref": "DB-02"}],
            }
        ]
        bad_syn = {
            "claims": [
                {"claim": "Fake event", "source_worker": "w1-database", "evidence_ref": "DB-99"},
                {"claim": "Fake worker", "source_worker": "w9-ghost", "evidence_ref": "DB-02"},
            ]
        }
        verdict = verify_synthesis_grounding(bad_syn, workers)
        self.assertFalse(verdict["grounding_ok"])
        self.assertEqual(len(verdict["bad_claims"]), 2)

    def test_hybrid_router_gate_avoids_over_orchestration(self) -> None:
        # INC-01 & INC-02: đơn hệ thống, confidence >= 0.85, không có dấu hiệu đa hệ thống -> single_route
        d1, info1 = should_use_direct_route(INCIDENTS[0])
        self.assertTrue(d1)
        self.assertEqual(info1["subsystem"], "auth")
        d2, info2 = should_use_direct_route(INCIDENTS[1])
        self.assertTrue(d2)
        self.assertEqual(info2["subsystem"], "payments")
        # INC-03 & INC-04: đa hệ thống hoặc mơ hồ -> escalate sang orchestrator
        d3, _ = should_use_direct_route(INCIDENTS[2])
        self.assertFalse(d3)
        d4, _ = should_use_direct_route(INCIDENTS[3])
        self.assertFalse(d4)


if __name__ == "__main__":
    unittest.main()
