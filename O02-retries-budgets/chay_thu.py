"""Chạy thực nghiệm O02: 5 kịch bản fault-injection + 1 worker gọi Gemini thật."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from gemini import call_model, extract_text, extract_usage
from orchestrator_o02 import run_resilient_batch
from resilience import Budget, CircuitBreaker, IdempotencyLedger, ToolError, run_with_retry, BudgetTracker

ROOT = Path(__file__).parent
OUT_JSON = ROOT / "run-result.json"
OUT_MD = ROOT / "log-retries-budgets.md"


def live_db_worker() -> dict:
    resp = call_model(
        "Bạn là kỹ sư DB trực sự cố. Trả lời ngắn gọn 1 câu tiếng Việt nêu nguyên nhân và hành động.",
        "db-primary: connection pool 50/50, PID 4412 giữ SHARE lock trên ledger_entries do migration không CONCURRENTLY.",
        output_tokens=150,
    )
    usage = extract_usage(resp)
    return {
        "summary": extract_text(resp),
        "input_tokens": usage["input_tokens"],
        "output_tokens": usage["output_tokens"],
        "latency_s": resp.get("_latency_s", 0.0),
    }


def main() -> int:
    scenarios: list[dict] = []

    # S1: Lỗi tạm thời 429 (có Retry-After) + 503 rồi hồi phục ở lượt 3 (kèm 1 worker gọi Gemini thật)
    pay_calls = 0

    def s1_payments() -> dict:
        nonlocal pay_calls
        pay_calls += 1
        if pay_calls == 1:
            raise ToolError("429 Too Many Requests", status_code=429, retry_after_s=0.15)
        if pay_calls == 2:
            raise ToolError("503 Service Unavailable", status_code=503)
        return {"summary": "payments ổn định sau retry (412 đơn pending)", "input_tokens": 220, "output_tokens": 80}

    s1 = run_resilient_batch(
        run_id="S1-transient-recovery",
        workers=[("database-live", live_db_worker), ("payments", s1_payments)],
        budget_cfg=Budget(max_time_s=60, max_steps=10, max_tokens=4000, max_cost_usd=0.05, max_concurrency=2, max_retries_per_run=2),
        max_retries_per_worker=2,
        breakers={"database-live": CircuitBreaker(failure_threshold=3), "payments": CircuitBreaker(failure_threshold=3)},
        base_backoff_s=0.05,
    )
    scenarios.append({"name": "S1_transient_recovery", "note": "429 (Retry-After) + 503 -> hồi phục lượt 3; max_retries_per_run=2 (<=20% của 10 steps)", "result": s1})

    # S2: Lỗi vĩnh viễn 401 -> dừng ngay sau 1 lượt, không retry; worker còn lại vẫn xong (graceful degradation)
    s2 = run_resilient_batch(
        run_id="S2-permanent-no-retry",
        workers=[
            ("auth", lambda: (_ for _ in ()).throw(ToolError("401 Invalid API token", status_code=401))),
            ("gateway", lambda: {"summary": "gateway 504 rate 18.6%", "input_tokens": 180, "output_tokens": 60}),
        ],
        budget_cfg=Budget(max_time_s=30, max_steps=8, max_tokens=3000, max_cost_usd=0.05, max_concurrency=2, max_retries_per_run=2),
        max_retries_per_worker=2,
    )
    scenarios.append({"name": "S2_permanent_no_retry", "note": "401 lỗi vĩnh viễn -> dừng ngay (0 retry), gateway vẫn hoàn tất", "result": s2})

    # S3: Server store TÁCH BIỆT khỏi client ledger -> request retry xuyên tới server lần 2, server tự dedup bằng idempotency_key
    client_ledger = IdempotencyLedger()
    server_db: dict[str, dict] = {}
    server_writes = 0
    server_dedup_hits = 0
    network_attempt = 0

    def s3_create_ticket(idem_key: str) -> dict:
        nonlocal server_writes, server_dedup_hits, network_attempt
        network_attempt += 1
        if idem_key in server_db:
            server_dedup_hits += 1
            return dict(server_db[idem_key])
        server_writes += 1
        ticket = {"ticket_id": f"TKT-{100 + server_writes}", "writes": server_writes}
        server_db[idem_key] = ticket
        if network_attempt == 1:
            # Giả lập: server ĐÃ ghi TKT-101 nhưng kết nối bị 504 trước khi client nhận response
            raise ToolError("504 timeout sau khi server đã tạo ticket", status_code=504)
        return dict(ticket)

    s3 = run_resilient_batch(
        run_id="S3-idempotent-ticket",
        workers=[("database", lambda: {"summary": "lock ledger_entries", "input_tokens": 150, "output_tokens": 50})],
        budget_cfg=Budget(max_time_s=30, max_steps=8, max_tokens=3000, max_cost_usd=0.05, max_concurrency=1, max_retries_per_run=2),
        ledger=client_ledger,
        side_effect_fn=s3_create_ticket,
        base_backoff_s=0.03,
    )
    s3["network_attempts"] = network_attempt
    s3["server_writes"] = server_writes
    s3["server_dedup_hits"] = server_dedup_hits
    scenarios.append({"name": "S3_idempotent_side_effect", "note": "timeout sau khi server ghi -> request retry chạm server lần 2, server dedup bằng idempotency_key (writes=1)", "result": s3})

    # S4: Hết ngân sách token giữa chừng -> trả kết quả tốt nhất kèm trạng thái partial_budget_exhausted
    s4 = run_resilient_batch(
        run_id="S4-budget-exhausted",
        workers=[
            ("database", lambda: {"summary": "lock DB PID 4412 (hoàn tất trước khi cạn ngân sách)", "input_tokens": 420, "output_tokens": 180}),
            ("payments", lambda: {"summary": "không được chạy vì vượt trần token", "input_tokens": 400, "output_tokens": 150}),
        ],
        budget_cfg=Budget(max_time_s=30, max_steps=10, max_tokens=500, max_cost_usd=0.05, max_concurrency=1, max_retries_per_run=2),
        base_backoff_s=0.02,
    )
    scenarios.append({"name": "S4_budget_exhausted_best_so_far", "note": "trần max_tokens=500 -> dừng an toàn và trả phần đã xong", "result": s4})

    # S5: Circuit breaker closed -> open -> fail-fast -> half_open -> closed
    cb = CircuitBreaker(failure_threshold=2, reset_timeout_s=0.05)
    bt = BudgetTracker(Budget(max_steps=10, max_retries_per_run=5))
    cb_events: list[dict] = []
    for _ in range(2):
        _, _, evs = run_with_retry("scanner", lambda: (_ for _ in ()).throw(ToolError("529 Overloaded", status_code=529)), bt, cb, max_retries=0)
        cb_events.extend(evs)
    _, _, ev_skip = run_with_retry("scanner", lambda: "never-called", bt, cb, max_retries=0)
    cb_events.extend(ev_skip)
    import time
    time.sleep(0.06)
    _, ok_val, ev_probe = run_with_retry("scanner", lambda: "probe-ok", bt, cb, max_retries=0)
    cb_events.extend(ev_probe)
    s5 = {"status": "recovered" if ok_val == "probe-ok" else "failed", "circuit": cb.snapshot(), "events": cb_events}
    scenarios.append({"name": "S5_circuit_breaker", "note": "529 x2 -> open (chặn fail-fast) -> half_open probe OK -> closed", "result": s5})

    OUT_JSON.write_text(json.dumps(scenarios, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Log chạy thật O02 — Retries, Circuit Breaker, Idempotency & Budgets",
        "",
        "| Kịch bản | Trạng thái | Workers xong / lỗi | Retries | Tokens | Cost (USD) | Ghi chú |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for s in scenarios:
        r = s["result"]
        if "budget" in r:
            b = r["budget"]
            lines.append(
                f"| `{s['name']}` | `{r['status']}` | {len(r['completed'])} / {len(r['failed'])} | "
                f"{b['retries_used']}/{b['max_retries_per_run']} | {b['tokens_used']}/{b['max_tokens']} | "
                f"{b['cost_usd']:.6f} | {s['note']} |"
            )
        else:
            lines.append(
                f"| `{s['name']}` | `{r['status']}` | - | - | - | - | {s['note']} |"
            )

    lines.extend(["", "## Chi tiết sự kiện tool lỗi & phục hồi", ""])
    for s in scenarios:
        lines.append(f"### {s['name']}")
        for ev in s["result"].get("events", []):
            lines.append(f"- `{json.dumps(ev, ensure_ascii=False)}`")
        if s["name"] == "S3_idempotent_side_effect":
            lines.append(
                f"- **Kiểm chứng không lặp tác dụng phụ (server_db tách biệt client ledger):** "
                f"`network_attempts={s['result']['network_attempts']}`, "
                f"`server_writes={s['result']['server_writes']}`, "
                f"`server_dedup_hits={s['result']['server_dedup_hits']}`, "
                f"`ticket={s['result']['side_effect']['result'].get('ticket_id')}`"
            )
        if s["name"] == "S4_budget_exhausted_best_so_far":
            lines.append(
                f"- **Lý do dừng ngân sách:** `{s['result']['budget']['exhausted_reason']}` | "
                f"kết quả giữ lại: `{[c['worker'] for c in s['result']['completed']]}`"
            )
        if s["name"] == "S5_circuit_breaker":
            lines.append(f"- **Chuyển trạng thái circuit:** `{s['result']['circuit']['transitions']}`")
        lines.append("")

    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Đã lưu: {OUT_JSON.name} và {OUT_MD.name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
