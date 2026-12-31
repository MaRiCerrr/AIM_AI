"""Bộ điều phối quét sự cố có retry, circuit breaker, idempotency và ngân sách (O02)."""
from __future__ import annotations

import concurrent.futures
from typing import Any, Callable

from resilience import Budget, BudgetExhaustedError, BudgetTracker, CircuitBreaker, IdempotencyLedger, run_with_retry


def run_resilient_batch(
    run_id: str,
    workers: list[tuple[str, Callable[[], dict[str, Any]]]],
    budget_cfg: Budget,
    max_retries_per_worker: int = 2,
    breakers: dict[str, CircuitBreaker] | None = None,
    ledger: IdempotencyLedger | None = None,
    side_effect_fn: Callable[[str], dict[str, Any]] | None = None,
    base_backoff_s: float = 0.05,
) -> dict[str, Any]:
    """Chạy song song các worker trong giới hạn concurrency và ngân sách chung."""
    tracker = BudgetTracker(budget_cfg)
    active_breakers = breakers if breakers is not None else {name: CircuitBreaker() for name, _ in workers}
    completed: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    all_events: list[dict[str, Any]] = []

    def _exec(name: str, fn: Callable[[], dict[str, Any]]) -> tuple[str, bool, Any, list[dict[str, Any]]]:
        ok, payload, evs = run_with_retry(
            name=name,
            fn=fn,
            budget=tracker,
            breaker=active_breakers.get(name),
            max_retries=max_retries_per_worker,
            base_backoff_s=base_backoff_s,
        )
        if ok and isinstance(payload, dict):
            tracker.record_usage(
                input_tokens=int(payload.get("input_tokens") or 0),
                output_tokens=int(payload.get("output_tokens") or 0),
            )
        return name, ok, payload, evs

    with concurrent.futures.ThreadPoolExecutor(max_workers=budget_cfg.max_concurrency) as pool:
        futs = [pool.submit(_exec, name, fn) for name, fn in workers]
        for fut in futs:
            name, ok, payload, evs = fut.result()
            all_events.extend(evs)
            if ok:
                completed.append({"worker": name, "result": payload})
            else:
                failed.append(
                    {
                        "worker": name,
                        "error_type": type(payload).__name__,
                        "error": str(payload)[:180],
                        "is_budget_stop": isinstance(payload, BudgetExhaustedError),
                    }
                )

    side_effect_result = None
    if side_effect_fn is not None and completed:
        idem_key = f"{run_id}:create_incident_ticket"
        active_ledger = ledger or IdempotencyLedger()

        def _guarded_side_effect() -> dict[str, Any]:
            if active_ledger.has(idem_key):
                return {"cached": True, "idempotency_key": idem_key, **active_ledger.get(idem_key)}
            out = side_effect_fn(idem_key)
            active_ledger.put(idem_key, out)
            return {"cached": False, "idempotency_key": idem_key, **out}

        ok_se, se_payload, se_evs = run_with_retry(
            name="create_incident_ticket",
            fn=_guarded_side_effect,
            budget=tracker,
            breaker=None,
            max_retries=2,
            base_backoff_s=base_backoff_s,
        )
        all_events.extend(se_evs)
        side_effect_result = {"ok": ok_se, "result": se_payload if ok_se else str(se_payload)}

    if tracker.exhausted_reason is not None and failed:
        status = "partial_budget_exhausted"
    elif failed:
        status = "partial_worker_failed"
    else:
        status = "complete"

    return {
        "run_id": run_id,
        "status": status,
        "completed": completed,
        "failed": failed,
        "side_effect": side_effect_result,
        "budget": tracker.snapshot(),
        "circuits": {k: v.snapshot() for k, v in active_breakers.items()},
        "events": all_events,
    }
