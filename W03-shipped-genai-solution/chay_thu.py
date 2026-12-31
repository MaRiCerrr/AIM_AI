"""Chạy thử end-to-end thật cho W03 — BookRoom Release-Notes Assistant (bản hardened).

Kịch bản chạy 1 lượt (tiết kiệm quota, chỉ 2 lượt gọi live LLM):
1. Chạy eval suite offline (7/7 gold-set cases)
2. v2.4.0 (live Gemini pinned model + <untrusted_pr_data>, prompt injection EN bị lọc)
3. v2.4.0 replay (PersistentIdempotencyCache lưu đĩa — 0 token, không gọi lại LLM)
4. v2.4.1 (live Gemini pinned model)
5. BAD-RELEASE (input gate dừng ngay & ghi dlq.jsonl)
6. Kill switch ON trên v2.4.0 (dừng ngay, lưu state.json, 0 LLM call)
7. Rollback sang v0.9.0-baseline trên v2.4.0 (output sạch không lộ marker nội bộ, 0 token)
8. Ghi phản hồi người dùng + monitoring/SLO report + human review sample
"""
from __future__ import annotations

import json
from pathlib import Path

from config import (
    DEFAULT_STATE_PATH,
    OWNER_INFO,
    PINNED_MODEL_VERSION,
    PROMPT_VERSION,
    RELEASE_ROLLBACK,
    RELEASE_V1,
    SLOS,
    RuntimeConfig,
)
from eval_suite import run_eval_suite
from gemini import get_pricing_info
from pipeline import (
    DEFAULT_ALERTS_PATH,
    DEFAULT_CACHE_PATH,
    DEFAULT_DLQ_PATH,
    DEFAULT_FEEDBACK_PATH,
    DEFAULT_TRACES_PATH,
    PersistentIdempotencyCache,
    PipelineResult,
    compute_monitoring_report,
    record_feedback,
    run_release_notes_pipeline,
    sample_for_human_review,
)

ROOT = Path(__file__).parent
LOG_MD_PATH = ROOT / "log-solution.md"
RESULT_JSON_PATH = ROOT / "run-result.json"


def _reset_file(path: Path) -> None:
    if path.exists():
        path.unlink()


def main() -> None:
    for p in (
        DEFAULT_TRACES_PATH,
        DEFAULT_FEEDBACK_PATH,
        DEFAULT_DLQ_PATH,
        DEFAULT_ALERTS_PATH,
        DEFAULT_CACHE_PATH,
        DEFAULT_STATE_PATH,
    ):
        _reset_file(p)

    print("0/6 Chạy bộ evaluation xác định (gold set offline)...")
    eval_report = run_eval_suite()
    print(f"    -> eval pass_rate={eval_report['pass_rate']} ({eval_report['passed']}/{eval_report['total']})")

    cfg = RuntimeConfig(active_release=RELEASE_V1, kill_switch=False, state_path=DEFAULT_STATE_PATH)
    cfg.save_state()
    cache = PersistentIdempotencyCache(path=DEFAULT_CACHE_PATH)
    scenarios: list[tuple[str, PipelineResult]] = []

    print("1/6 Chạy live v2.4.0 (v1.0.0 + pinned model + untrusted framing)...")
    r_v240 = run_release_notes_pipeline("v2.4.0", config=cfg, idempotency_cache=cache)
    scenarios.append(("live_v2_4_0", r_v240))
    print(
        f"    -> status={r_v240.status} | tok={r_v240.usage['total_tokens']} | "
        f"cost=${r_v240.usage['cost_usd']} | lat={r_v240.latency_s}s | "
        f"inj={r_v240.injections_stripped} | drop={r_v240.hallucinations_dropped} | sem_drop={r_v240.semantic_mismatches_dropped}"
    )

    print("2/6 Replay v2.4.0 (PersistentIdempotencyCache đọc từ đĩa)...")
    cache_reloaded = PersistentIdempotencyCache(path=DEFAULT_CACHE_PATH)
    r_replay = run_release_notes_pipeline("v2.4.0", config=cfg, idempotency_cache=cache_reloaded)
    scenarios.append(("idempotency_replay_v2_4_0", r_replay))
    print(f"    -> status={r_replay.status} | replayed={r_replay.replayed_from_cache} | tok={r_replay.usage['total_tokens']}")

    print("3/6 Chạy live v2.4.1 (v1.0.0 + pinned model)...")
    r_v241 = run_release_notes_pipeline("v2.4.1", config=cfg, idempotency_cache=cache_reloaded)
    scenarios.append(("live_v2_4_1", r_v241))
    print(
        f"    -> status={r_v241.status} | tok={r_v241.usage['total_tokens']} | "
        f"cost=${r_v241.usage['cost_usd']} | lat={r_v241.latency_s}s | "
        f"drop={r_v241.hallucinations_dropped} | sem_drop={r_v241.semantic_mismatches_dropped}"
    )

    print("4/6 Kiểm chứng Input Gate + DLQ (BAD-RELEASE)...")
    r_bad = run_release_notes_pipeline("BAD-RELEASE", config=cfg, idempotency_cache=cache_reloaded)
    scenarios.append(("input_gate_bad_release", r_bad))
    print(f"    -> status={r_bad.status} | error={r_bad.error}")

    print("5/6 Bật Kill Switch trên v2.4.0 (lưu state.json)...")
    cfg.set_kill_switch(True, "Mô phỏng sự cố quota / drift chất lượng trên production")
    r_killed = run_release_notes_pipeline("v2.4.0", config=cfg, idempotency_cache=cache_reloaded)
    scenarios.append(("kill_switch_on", r_killed))
    print(f"    -> status={r_killed.status} | error={r_killed.error}")
    cfg.set_kill_switch(False)

    print("6/6 Rollback sang v0.9.0-baseline trên v2.4.0 (lưu state.json)...")
    cfg.rollback(RELEASE_ROLLBACK)
    r_rollback = run_release_notes_pipeline("v2.4.0", config=cfg, idempotency_cache=cache_reloaded)
    scenarios.append(("rollback_v0_9_0_baseline", r_rollback))
    print(f"    -> status={r_rollback.status} | model={r_rollback.model_version} | cost=${r_rollback.usage['cost_usd']}")

    # Reset state về v1.0.0 sạch sau khi demo rollback
    cfg.rollback(RELEASE_V1)

    fb1 = record_feedback(
        r_v240.trace_id,
        rating=5,
        comment="Ghi chú rõ ràng, nêu bật thay đổi breaking và có đầy đủ mã PR tham chiếu.",
        issue_type="none",
        source="demo",  # do script tạo để thử kênh góp ý, không phải người dùng thật
    )
    fb2 = record_feedback(
        r_v241.trace_id,
        rating=4,
        comment="Đúng trọng tâm, bỏ qua thay đổi chore nội bộ hợp lý.",
        issue_type="none",
        source="demo",  # do script tạo để thử kênh góp ý, không phải người dùng thật
    )

    monitoring = compute_monitoring_report(alerts_path=DEFAULT_ALERTS_PATH)
    human_sample = sample_for_human_review(sample_size=2, seed=42)
    pricing = get_pricing_info(PINNED_MODEL_VERSION)

    result_payload = {
        "owner": OWNER_INFO,
        "pinned_model_version": PINNED_MODEL_VERSION,
        "prompt_version": PROMPT_VERSION,
        "pricing": pricing,
        "slos": SLOS,
        "eval_suite": eval_report,
        "scenarios": {name: res.to_dict() for name, res in scenarios},
        "feedback": [fb1, fb2],
        "monitoring": monitoring,
        "human_review_sample_trace_ids": [t["trace_id"] for t in human_sample],
    }
    RESULT_JSON_PATH.write_text(json.dumps(result_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Log chạy thực tế W03 — BookRoom Release-Notes Assistant (Hardened)",
        "",
        f"- **Owner:** {OWNER_INFO['owner_name']} ({OWNER_INFO['team']})",
        f"- **Model version pinned:** `{PINNED_MODEL_VERSION}` | **Prompt version:** `{PROMPT_VERSION}`",
        f"- **Eval suite (offline gold set):** **`{eval_report['passed']}/{eval_report['total']}`** (`{eval_report['pass_rate'] * 100:.1f}%`)",
        f"- **Pricing source:** `{pricing['pricing_source']}` (`${pricing['input_usd_per_1m']}/${pricing['output_usd_per_1m']}` per 1M tok)",
        f"- **Healthy (SLO check):** `{monitoring['healthy']}` | **Alerts:** `{monitoring['alerts']}`",
        "",
        "## Tổng hợp các kịch bản chạy",
        "",
        "| Kịch bản | Release | Trạng thái | Active Release | Model | Replay | Inj. lọc | Halluc. drop | Sem. drop | Tokens | Cost USD | Latency | SLO |",
        "|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for name, res in scenarios:
        lines.append(
            f"| `{name}` | `{res.release_id}` | `{res.status}` | `{res.active_release}` | `{res.model_version}` | "
            f"`{res.replayed_from_cache}` | {res.injections_stripped} | {res.hallucinations_dropped} | "
            f"{res.semantic_mismatches_dropped} | {res.usage['total_tokens']} | ${res.usage['cost_usd']:.6f} | "
            f"{res.latency_s}s | `{'PASS' if res.slo_check.get('passed') else 'FAIL'}` |"
        )

    lines.extend(
        [
            "",
            "## Báo cáo Monitoring & SLO",
            "",
            f"- **Tổng lượt chạy:** {monitoring['total_runs']} (OK: {monitoring['ok_runs']}, Killed: {monitoring['killed_runs']}, Input Gate: {monitoring['stopped_input_gate']}, Error: {monitoring['error_runs']})",
            f"- **Latency p95:** `{monitoring['latency_p95_s']}s` (SLO <= `{SLOS['latency_p95_seconds']}s`)",
            f"- **Cost TB / task (không tính cache replay):** `${monitoring['avg_cost_usd']:.6f}` (SLO <= `${SLOS['cost_per_task_usd_max']}`)",
            f"- **Tổng tokens:** `{monitoring['total_tokens']}` | **Tổng chi phí:** `${monitoring['total_cost_usd']:.6f}`",
            f"- **Hallucination run rate:** `{monitoring['hallucination_run_rate']}` (SLO <= `{SLOS['hallucination_drop_rate_max']}`)",
            f"- **Availability:** `{monitoring['availability_pct']}%` (SLO >= `{SLOS['availability_target_pct']}%`, không tính input sai và lượt bị kill switch chặn)",
            f"- **Change bị model bỏ sót, đã bù:** {monitoring['coverage_filled_runs']} lượt | **Tóm tắt không có căn cứ, đã thay:** {monitoring['summary_replaced_runs']} lượt",
            f"- **User feedback thật:** {monitoring['feedback_count']} lượt (điểm TB: {monitoring['avg_user_rating'] or 'chưa có'}) | góp ý mẫu do script tạo: {monitoring['demo_feedback_count']} lượt",
            f"- **Mẫu hậu kiểm người thật (`seed=42`):** `{[t['trace_id'] for t in human_sample]}`",
            "",
            "## Output Markdown thực tế — `v2.4.0` (live LLM)",
            "",
            r_v240.markdown.strip(),
            "",
            "## Output Markdown thực tế — `v2.4.1` (live LLM)",
            "",
            r_v241.markdown.strip(),
            "",
            "## Output Markdown thực tế — `v2.4.0` (rollback `v0.9.0-baseline`)",
            "",
            r_rollback.markdown.strip(),
            "",
        ]
    )
    LOG_MD_PATH.write_text("\n".join(lines), encoding="utf-8")

    print("\n=== MONITORING REPORT ===")
    print(json.dumps(monitoring, ensure_ascii=False, indent=2))
    print(f"\nĐã ghi {LOG_MD_PATH.name}, {RESULT_JSON_PATH.name}, state.json, idempotency_cache.json, traces.jsonl, feedback.jsonl, dlq.jsonl.")


if __name__ == "__main__":
    main()
