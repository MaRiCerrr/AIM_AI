"""Cơ chế chịu lỗi và ngân sách cho Orchestrator (O02).

Bao gồm:
1. Phân loại lỗi: transient (429, 500, 502, 503, 504, 529, timeout) vs permanent (400, 401, 403, 404).
2. Exponential backoff có jitter + tôn trọng Retry-After.
3. IdempotencyLedger đảm bảo retry không lặp tác dụng phụ.
4. CircuitBreaker (closed -> open -> half_open -> closed).
5. Budget & BudgetTracker trên 5 chiều: time, steps, tokens, cost_usd, concurrency (+ retry budget).
"""
from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

TRANSIENT_CODES = frozenset({408, 429, 500, 502, 503, 504, 529})
PERMANENT_CODES = frozenset({400, 401, 403, 404, 422})


class ToolError(Exception):
    """Lỗi từ tool/worker có kèm status_code và retry_after_s."""

    def __init__(self, message: str, status_code: int | None = None, retry_after_s: float | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after_s = retry_after_s


class CircuitOpenError(RuntimeError):
    pass


class BudgetExhaustedError(RuntimeError):
    def __init__(self, dimension: str, detail: str):
        super().__init__(f"Hết ngân sách [{dimension}]: {detail}")
        self.dimension = dimension


def classify_error(exc: BaseException) -> str:
    """Trả về 'transient' hoặc 'permanent'."""
    code = getattr(exc, "status_code", None)
    if code in PERMANENT_CODES:
        return "permanent"
    if code in TRANSIENT_CODES:
        return "transient"
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return "transient"
    if isinstance(exc, (ValueError, KeyError, TypeError, PermissionError)):
        return "permanent"
    return "permanent"


def compute_backoff(
    attempt: int,
    base_s: float = 0.05,
    max_s: float = 2.0,
    retry_after_s: float | None = None,
    rng: random.Random | None = None,
) -> float:
    """Exponential backoff + full jitter; ưu tiên retry_after_s nếu lớn hơn."""
    r = rng or random
    cap = min(max_s, base_s * (2**attempt))
    jittered = cap * (0.5 + 0.5 * r.random())
    if retry_after_s is not None and retry_after_s > 0:
        return max(jittered, float(retry_after_s))
    return round(jittered, 4)


@dataclass(frozen=True)
class Budget:
    max_time_s: float = 60.0
    max_steps: int = 10
    max_tokens: int = 8000
    max_cost_usd: float = 0.05
    max_concurrency: int = 2
    max_retries_per_run: int = 4
    input_cost_per_1k: float = 0.0001
    output_cost_per_1k: float = 0.0004


class BudgetTracker:
    """Theo dõi ngân sách dùng chung trên 5 chiều + retry budget (thread-safe)."""

    def __init__(self, budget: Budget, clock: Callable[[], float] = time.monotonic):
        self.budget = budget
        self._clock = clock
        self._start = clock()
        self._lock = threading.Lock()
        self.steps_used = 0
        self.retries_used = 0
        self.tokens_used = 0
        self.cost_usd = 0.0
        self.exhausted_reason: str | None = None

    def elapsed_s(self) -> float:
        return round(self._clock() - self._start, 3)

    def check_before_step(self, is_retry: bool = False) -> None:
        with self._lock:
            elapsed = self._clock() - self._start
            if elapsed >= self.budget.max_time_s:
                self.exhausted_reason = f"time ({elapsed:.2f}s >= {self.budget.max_time_s}s)"
                raise BudgetExhaustedError("time", self.exhausted_reason)
            if self.steps_used >= self.budget.max_steps:
                self.exhausted_reason = f"steps ({self.steps_used} >= {self.budget.max_steps})"
                raise BudgetExhaustedError("steps", self.exhausted_reason)
            if self.tokens_used >= self.budget.max_tokens:
                self.exhausted_reason = f"tokens ({self.tokens_used} >= {self.budget.max_tokens})"
                raise BudgetExhaustedError("tokens", self.exhausted_reason)
            if self.cost_usd >= self.budget.max_cost_usd:
                self.exhausted_reason = f"cost_usd ({self.cost_usd:.6f} >= {self.budget.max_cost_usd:.6f})"
                raise BudgetExhaustedError("cost_usd", self.exhausted_reason)
            if is_retry and self.retries_used >= self.budget.max_retries_per_run:
                self.exhausted_reason = f"retries ({self.retries_used} >= {self.budget.max_retries_per_run})"
                raise BudgetExhaustedError("retries", self.exhausted_reason)
            self.steps_used += 1
            if is_retry:
                self.retries_used += 1

    def record_usage(self, input_tokens: int = 0, output_tokens: int = 0) -> None:
        with self._lock:
            in_t = max(0, int(input_tokens))
            out_t = max(0, int(output_tokens))
            self.tokens_used += in_t + out_t
            self.cost_usd += (in_t / 1000.0) * self.budget.input_cost_per_1k + (
                out_t / 1000.0
            ) * self.budget.output_cost_per_1k
            if self.tokens_used >= self.budget.max_tokens and self.exhausted_reason is None:
                self.exhausted_reason = f"tokens ({self.tokens_used} >= {self.budget.max_tokens})"
            if self.cost_usd >= self.budget.max_cost_usd and self.exhausted_reason is None:
                self.exhausted_reason = f"cost_usd ({self.cost_usd:.6f} >= {self.budget.max_cost_usd:.6f})"

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "elapsed_s": round(self._clock() - self._start, 3),
                "max_time_s": self.budget.max_time_s,
                "steps_used": self.steps_used,
                "max_steps": self.budget.max_steps,
                "retries_used": self.retries_used,
                "max_retries_per_run": self.budget.max_retries_per_run,
                "tokens_used": self.tokens_used,
                "max_tokens": self.budget.max_tokens,
                "cost_usd": round(self.cost_usd, 6),
                "max_cost_usd": self.budget.max_cost_usd,
                "max_concurrency": self.budget.max_concurrency,
                "exhausted_reason": self.exhausted_reason,
            }


class CircuitBreaker:
    """Circuit breaker per target: closed -> open -> half_open -> closed."""

    def __init__(self, failure_threshold: int = 2, reset_timeout_s: float = 0.2, clock: Callable[[], float] = time.monotonic):
        self.failure_threshold = failure_threshold
        self.reset_timeout_s = reset_timeout_s
        self._clock = clock
        self._lock = threading.Lock()
        self.state = "closed"
        self.consecutive_failures = 0
        self.opened_at: float | None = None
        self.transitions: list[dict[str, Any]] = []

    def _set_state(self, new_state: str, reason: str) -> None:
        if new_state != self.state:
            self.transitions.append({"from": self.state, "to": new_state, "reason": reason})
            self.state = new_state

    def allow_request(self) -> bool:
        with self._lock:
            if self.state == "closed":
                return True
            if self.state == "open":
                if self.opened_at is not None and (self._clock() - self.opened_at) >= self.reset_timeout_s:
                    self._set_state("half_open", "reset_timeout_elapsed")
                    return True
                return False
            # half_open cho phép 1 request thăm dò
            return True

    def record_success(self) -> None:
        with self._lock:
            self.consecutive_failures = 0
            self.opened_at = None
            self._set_state("closed", "probe_or_call_succeeded")

    def record_transient_failure(self, reason: str = "") -> None:
        with self._lock:
            self.consecutive_failures += 1
            if self.state == "half_open" or self.consecutive_failures >= self.failure_threshold:
                self.opened_at = self._clock()
                self._set_state("open", reason or f"failures={self.consecutive_failures}")

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "state": self.state,
                "consecutive_failures": self.consecutive_failures,
                "transitions": list(self.transitions),
            }


class IdempotencyLedger:
    """Lưu kết quả tác dụng phụ theo idempotency_key để retry không lặp side effect."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._store: dict[str, Any] = {}
        self.dedup_hits = 0

    def has(self, key: str) -> bool:
        with self._lock:
            return key in self._store

    def get(self, key: str) -> Any:
        with self._lock:
            self.dedup_hits += 1
            return self._store[key]

    def put(self, key: str, value: Any) -> None:
        with self._lock:
            self._store[key] = value

    def keys(self) -> list[str]:
        with self._lock:
            return list(self._store.keys())


def run_with_retry(
    name: str,
    fn: Callable[[], Any],
    budget: BudgetTracker,
    breaker: CircuitBreaker | None = None,
    max_retries: int = 2,
    base_backoff_s: float = 0.05,
    max_backoff_s: float = 1.0,
    sleep_fn: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
) -> tuple[bool, Any, list[dict[str, Any]]]:
    """Chạy fn có giới hạn retry, backoff+jitter, budget, circuit breaker và phân loại lỗi."""
    events: list[dict[str, Any]] = []
    for attempt in range(max_retries + 1):
        if breaker is not None and not breaker.allow_request():
            events.append({"target": name, "attempt": attempt + 1, "outcome": "circuit_open_skip"})
            return False, CircuitOpenError(f"Circuit breaker đang mở cho {name}"), events

        try:
            budget.check_before_step(is_retry=(attempt > 0))
        except BudgetExhaustedError as exc:
            events.append(
                {
                    "target": name,
                    "attempt": attempt + 1,
                    "outcome": "budget_exhausted",
                    "dimension": exc.dimension,
                    "error": str(exc),
                }
            )
            return False, exc, events

        try:
            result = fn()
            if breaker is not None:
                breaker.record_success()
            events.append({"target": name, "attempt": attempt + 1, "outcome": "ok"})
            return True, result, events
        except Exception as exc:  # noqa: BLE001
            kind = classify_error(exc)
            if kind == "transient" and breaker is not None:
                breaker.record_transient_failure(f"{type(exc).__name__}: {str(exc)[:80]}")
            ev: dict[str, Any] = {
                "target": name,
                "attempt": attempt + 1,
                "outcome": "error",
                "error_kind": kind,
                "status_code": getattr(exc, "status_code", None),
                "error": f"{type(exc).__name__}: {str(exc)[:140]}",
            }
            if kind == "permanent" or attempt >= max_retries:
                ev["action"] = "stop_no_retry" if kind == "permanent" else "stop_max_retries"
                events.append(ev)
                return False, exc, events
            wait_s = compute_backoff(
                attempt,
                base_s=base_backoff_s,
                max_s=max_backoff_s,
                retry_after_s=getattr(exc, "retry_after_s", None),
                rng=rng,
            )
            ev["action"] = "retry"
            ev["backoff_s"] = wait_s
            ev["honored_retry_after"] = getattr(exc, "retry_after_s", None) is not None
            events.append(ev)
            sleep_fn(wait_s)
    return False, RuntimeError("Unexpected retry exit"), events
