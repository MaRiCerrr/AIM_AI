"""Unit test offline cho O02 (retries, backoff, idempotency, circuit breaker, budgets)."""
from __future__ import annotations

import random
import unittest

from orchestrator_o02 import run_resilient_batch
from resilience import (
    Budget,
    BudgetTracker,
    CircuitBreaker,
    IdempotencyLedger,
    ToolError,
    classify_error,
    run_with_retry,
)


class TestO02Offline(unittest.TestCase):
    def test_error_taxonomy(self) -> None:
        self.assertEqual(classify_error(ToolError("rate limit", status_code=429)), "transient")
        self.assertEqual(classify_error(ToolError("overloaded", status_code=529)), "transient")
        self.assertEqual(classify_error(ToolError("gateway timeout", status_code=504)), "transient")
        self.assertEqual(classify_error(TimeoutError("socket timeout")), "transient")
        self.assertEqual(classify_error(ToolError("bad request", status_code=400)), "permanent")
        self.assertEqual(classify_error(ToolError("unauthorized", status_code=401)), "permanent")
        self.assertEqual(classify_error(ToolError("not found", status_code=404)), "permanent")

    def test_transient_retries_with_backoff_and_retry_after(self) -> None:
        calls = 0
        sleeps: list[float] = []

        def flaky() -> str:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise ToolError("429 too many requests", status_code=429, retry_after_s=0.3)
            if calls == 2:
                raise ToolError("503 unavailable", status_code=503)
            return "recovered"

        ok, res, evs = run_with_retry(
            "payments",
            flaky,
            budget=BudgetTracker(Budget(max_steps=5, max_retries_per_run=3)),
            max_retries=2,
            base_backoff_s=0.05,
            sleep_fn=sleeps.append,
            rng=random.Random(1),
        )
        self.assertTrue(ok)
        self.assertEqual(res, "recovered")
        self.assertEqual(calls, 3)
        self.assertGreaterEqual(sleeps[0], 0.3)  # tôn trọng Retry-After
        self.assertTrue(evs[0]["honored_retry_after"])

    def test_permanent_error_stops_immediately(self) -> None:
        calls = 0

        def bad_auth() -> str:
            nonlocal calls
            calls += 1
            raise ToolError("401 invalid token", status_code=401)

        ok, _, evs = run_with_retry(
            "auth",
            bad_auth,
            budget=BudgetTracker(Budget(max_steps=5, max_retries_per_run=3)),
            max_retries=3,
        )
        self.assertFalse(ok)
        self.assertEqual(calls, 1)
        self.assertEqual(evs[0]["action"], "stop_no_retry")

    def test_idempotent_side_effect_never_duplicates(self) -> None:
        server_writes = 0
        server_dedup_hits = 0
        server_db: dict[str, dict] = {}
        client_ledger = IdempotencyLedger()
        attempt = 0

        def side_effect(key: str) -> dict:
            nonlocal server_writes, server_dedup_hits, attempt
            attempt += 1
            if key in server_db:
                server_dedup_hits += 1
                return dict(server_db[key])
            server_writes += 1
            server_db[key] = {"ticket_id": f"TKT-{server_writes}"}
            if attempt == 1:
                raise ToolError("504 timeout sau khi server đã ghi", status_code=504)
            return dict(server_db[key])

        res = run_resilient_batch(
            run_id="run-idem",
            workers=[("database", lambda: {"summary": "ok", "input_tokens": 100, "output_tokens": 50})],
            budget_cfg=Budget(max_steps=6, max_retries_per_run=2, max_concurrency=1),
            ledger=client_ledger,
            side_effect_fn=side_effect,
            base_backoff_s=0.01,
        )
        self.assertEqual(attempt, 2)
        self.assertEqual(server_writes, 1)
        self.assertEqual(server_dedup_hits, 1)
        self.assertTrue(res["side_effect"]["ok"])
        self.assertEqual(res["side_effect"]["result"]["ticket_id"], "TKT-1")

    def test_budget_exhausted_returns_best_so_far(self) -> None:
        res = run_resilient_batch(
            run_id="run-tight",
            workers=[
                ("w1-ok", lambda: {"summary": "lock db", "input_tokens": 450, "output_tokens": 200}),
                ("w2-over", lambda: {"summary": "should stop", "input_tokens": 450, "output_tokens": 200}),
            ],
            budget_cfg=Budget(max_tokens=500, max_steps=10, max_concurrency=1),
            base_backoff_s=0.01,
        )
        self.assertEqual(res["status"], "partial_budget_exhausted")
        self.assertEqual(len(res["completed"]), 1)
        self.assertEqual(len(res["failed"]), 1)
        self.assertIn("tokens", res["budget"]["exhausted_reason"])

    def test_circuit_breaker_closed_open_half_open_closed(self) -> None:
        now = 0.0
        cb = CircuitBreaker(failure_threshold=2, reset_timeout_s=5.0, clock=lambda: now)
        self.assertTrue(cb.allow_request())
        cb.record_transient_failure("529 #1")
        self.assertEqual(cb.state, "closed")
        cb.record_transient_failure("529 #2")
        self.assertEqual(cb.state, "open")
        self.assertFalse(cb.allow_request())
        now = 6.0
        self.assertTrue(cb.allow_request())
        self.assertEqual(cb.state, "half_open")
        cb.record_success()
        self.assertEqual(cb.state, "closed")


if __name__ == "__main__":
    unittest.main()
