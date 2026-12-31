"""Chấm lại run-result.json đã lưu bằng bộ chấm và đơn giá hiện tại (offline, không gọi API).

Token và finding giữ nguyên như lượt chạy; chỉ tính lại chi phí, điểm chất lượng và bước đối chiếu.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from gemini import estimate_cost_usd
from workflow import (
    VALID_CATEGORIES,
    StageTrace,
    WorkflowResult,
    grade_against_ground_truth,
    reconcile_findings,
    summarize_quality_vs_cost,
    summarize_variance,
)

ROOT = Path(__file__).parent


def regrade(raw: dict, pr: dict) -> WorkflowResult:
    r = WorkflowResult(**{**raw, "traces": [StageTrace(**t) for t in raw["traces"]]})
    for t in r.traces:
        t.cost_usd = estimate_cost_usd(t.input_tokens, t.output_tokens, t.cached_tokens, model=r.model)
    r.cost_usd = round(sum(t.cost_usd for t in r.traces), 6)
    if r.mode.startswith("parallel"):
        r.findings, r.reconciliation = reconcile_findings(r.findings)
    dims = ("security",) if r.mode == "voting_security" else VALID_CATEGORIES
    r.quality = grade_against_ground_truth(r.findings, pr, r.rubric, cost_usd=r.cost_usd, dimensions=dims)
    return r


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    prs = {p["id"]: p for p in json.loads((ROOT / "changes.json").read_text(encoding="utf-8"))}
    saved = json.loads((ROOT / "run-result.json").read_text(encoding="utf-8"))
    # Bỏ 2 ca guard demo ở cuối (fault-injection và input rỗng).
    rows = [regrade(x, prs[x["pr_id"]]) for x in saved["results"][:-2]]
    n_live = sum(s["runs"] for s in saved["summary"])

    print("| Chế độ | Số PR | Lỗi tìm đúng | Precision TB | Chất lượng TB | Tokens TB | Chi phí TB | Cost/Defect | Δ chất lượng | Tỉ lệ tok |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in summarize_quality_vs_cost(rows[:n_live]):
        d, t, c = s["quality_delta_vs_baseline"], s["token_ratio_vs_baseline"], s["cost_per_defect_usd"]
        print(
            f"| `{s['mode']}` | {s['runs']} | {s['defects_found']}/{s['defects_total']} | {s['avg_precision']} | {s['avg_quality']} | "
            f"{s['avg_tokens']} | ${s['avg_cost_usd']:.6f} | {'-' if c is None else f'${c:.6f}'} | "
            f"{'-' if d is None else f'{d:+.1f}'} | {'-' if t is None else f'{t}x'} |"
        )
    trials = [r for r in rows if r.pr_id == "PR-04" and r.mode in ("single_pass", "parallel_sectioning")]
    print()
    for v in summarize_variance(trials):
        print(f"- PR-04 {v['mode']} (n={v['trials']}): quality {v['quality_mean']} ± {v['quality_std']} ({v['quality_min']}–{v['quality_max']})")
    untracked = sum(t.total_tokens for r in rows for t in r.traces if t.total_tokens and not t.input_tokens)
    if untracked:
        print(f"- {untracked} token của LLM judge không tách input/output nên chưa tính vào chi phí ở bảng trên.")


if __name__ == "__main__":
    main()
