"""Chạy thật benchmark W02 nâng cấp trên 4 PR BookRoom + live Refiner + live Voting + LLM-as-Judge + 2 guard demo."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from gemini import GAP_SECONDS, MODEL, get_pricing_info
from workflow import (
    BRANCH_TIMEOUT_SECONDS,
    DEFAULT_DLQ_PATH,
    MAX_EVAL_ITERATIONS,
    RUBRIC_PASS_THRESHOLD,
    RUN_TIMEOUT_SECONDS,
    run_llm_judge,
    run_parallel_evaluator,
    run_parallel_sectioning,
    run_single_pass,
    run_voting_security,
    summarize_quality_vs_cost,
    summarize_variance,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).parent
CHANGES_PATH = ROOT / "changes.json"
RESULT_PATH = ROOT / "run-result.json"
LOG_PATH = ROOT / "log-workflow.md"


def _fault_inject_weak_caller(*, system: str, prompt: str, timeout: float) -> dict:
    """Mock yếu để chứng minh giới hạn vòng lặp cứng MAX_EVAL_ITERATIONS và ghi DLQ."""
    if "Refiner" in prompt:
        payload = {"findings": []}
    elif "CHỈ phân tích khoảng trống kiểm thử" in prompt:
        payload = {
            "findings": [
                {
                    "id": "T1",
                    "category": "test",
                    "severity": "high",
                    "title": "Thiếu test race condition",
                    "detail": "Chưa có test đồng thời",
                    "suggestion": "Viết test gửi 2 request đặt phòng song song assert HTTP 409",
                    "citations": ["if len(existing) > 0:"],
                }
            ]
        }
    else:
        payload = {
            "findings": [
                {
                    "id": "S1",
                    "category": "security",
                    "severity": "critical",
                    "title": "SQL Injection",
                    "detail": "Nối chuỗi trực tiếp vào SQL",
                    "suggestion": "Dùng parameterized query cho room_id",
                    "citations": ["SELECT id FROM bookings WHERE room_id = ' + str(room_id)"],
                }
            ]
        }
    return {
        "outputs": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        "usage": {
            "total_input_tokens": 180,
            "total_output_tokens": 90,
            "total_cached_tokens": 0,
            "total_tokens": 270,
        },
        "_api_latency_s": 0.0,
        "_wait_s": 0.0,
        "_latency_s": 0.0,
        "_attempts": 1,
    }


def _render_markdown(
    all_results: list,
    summary: list[dict],
    variance: list[dict],
    pricing_info: dict,
    judge_comparison: dict,
    voting_result,
    refiner_demo: tuple,
    dlq_lines: list[dict],
    ts: str,
) -> str:
    lines = [
        "# Log chạy W02 — Parallel & Evaluator Workflows (bản hoàn thiện)",
        "",
        f"- **Thời điểm:** `{ts}`",
        f"- **Model:** `{MODEL}` | **Pricing source:** `{pricing_info['pricing_source']}` (`${pricing_info['input_usd_per_1m']}/${pricing_info['output_usd_per_1m']}` per 1M tok) | **Client rate-limit gap:** `{GAP_SECONDS}s`",
        f"- **Timeout riêng từng nhánh:** `{BRANCH_TIMEOUT_SECONDS}` | toàn lượt `{RUN_TIMEOUT_SECONDS}s`",
        f"- **Ngưỡng rubric evaluator:** `{RUBRIC_PASS_THRESHOLD}` | **Giới hạn vòng lặp cứng:** `MAX_EVAL_ITERATIONS = {MAX_EVAL_ITERATIONS}`",
        "",
        "## 1. Bảng so sánh Chất lượng vs Chi phí (live 4 PR)",
        "",
        "| Chế độ | Số PR | Chất lượng TB | Lỗi tìm đúng | Recall TB | Precision TB | Rubric TB | Tokens TB | Chi phí TB | Cost/Defect | API Lat TB | Wait TB | Eff. Parallel | Δ chất lượng | Tỉ lệ tok |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summary:
        cpd = f"${s['cost_per_defect_usd']:.6f}" if s["cost_per_defect_usd"] is not None else "-"
        delta = s["quality_delta_vs_baseline"]
        ratio = s["token_ratio_vs_baseline"]
        lines.append(
            f"| `{s['mode']}` | {s['runs']} | {s['avg_quality']} | {s['defects_found']}/{s['defects_total']} | {s['avg_defect_recall']} | "
            f"{s['avg_precision']} | {s['avg_rubric_score']} | {s['avg_tokens']} | "
            f"${s['avg_cost_usd']:.6f} | {cpd} | {s['avg_api_latency_s']}s | "
            f"{s['avg_wait_s']}s | {s['avg_effective_parallel_s']}s | "
            f"{'-' if delta is None else f'{delta:+.1f}'} | {'-' if ratio is None else f'{ratio}x'} |"
        )

    base_r, ref_r = refiner_demo
    lines.extend(
        [
            "",
            f"## 2. Minh chứng live vòng lặp Evaluator-Refiner (`single_then_evaluator` trên {base_r.pr_id})",
            "",
            f"- **Trước Refiner (`{base_r.run_id}`):** status=`{base_r.status}`, findings=`{len(base_r.findings)}`, rubric=`{base_r.rubric.get('score')}` (passed={base_r.rubric.get('passed')}), quality=`{base_r.quality.get('composite_quality')}`, recall=`{base_r.quality.get('defect_recall')}`, tokens=`{base_r.total_tokens}`.",
            f"- **Sau Refiner (`{ref_r.run_id}`):** status=`{ref_r.status}`, iterations=`{ref_r.iterations_used}/{ref_r.max_iterations}`, findings=`{len(ref_r.findings)}`, rubric=`{ref_r.rubric.get('score')}` (passed={ref_r.rubric.get('passed')}), quality=`{ref_r.quality.get('composite_quality')}`, recall=`{ref_r.quality.get('defect_recall')}`, tokens=`{ref_r.total_tokens}` (tăng `+{ref_r.total_tokens - base_r.total_tokens}` tok).",
            "",
            "## 3. Minh chứng live Sectioning vs Voting (`voting_security` k=3, min_votes=2 trên PR-02)",
            "",
            f"- **Run ID:** `{voting_result.run_id}` | status=`{voting_result.status}` | tokens=`{voting_result.total_tokens}` | cost=`${voting_result.cost_usd:.6f}` | API lat=`{voting_result.api_latency_s}s` | wait=`{voting_result.wait_s}s` | eff. parallel=`{voting_result.effective_parallel_latency_s}s`.",
            f"- **Số phát hiện đồng thuận (>=2/3 mẫu):** `{len(voting_result.findings)}` | security-only recall=`{voting_result.quality.get('defect_recall')}` | security rubric=`{voting_result.rubric.get('score')}`.",
        ]
    )
    for f in voting_result.findings:
        lines.append(f"  - [{f.get('votes')}/3 votes] `{f.get('severity')}` — {f.get('title')}")

    lines.extend(
        [
            "",
            "## 4. So sánh LLM-as-a-Judge độc lập trên PR-04 (độ sâu & actionability, thang 1–5)",
            "",
            "| Bản review | Test depth | Security depth | Actionability | Overall | Shallow findings | Tokens |",
            "|---|---:|---:|---:|---:|---|---:|",
        ]
    )
    for label, j in judge_comparison.items():
        if j.get("status") == "ok":
            shallow = ", ".join(j.get("shallow_findings") or []) or "Không"
            lines.append(
                f"| `{label}` | {j.get('test_depth')} | {j.get('security_depth')} | "
                f"{j.get('actionability')} | {j.get('overall')} | {shallow} | {j.get('total_tokens')} |"
            )
        else:
            lines.append(f"| `{label}` | ERR | ERR | ERR | ERR | {j.get('error')} | 0 |")

    lines.extend(
        [
            "",
            "## 5. Chi tiết từng lần chạy",
            "",
            "| Run ID | PR | Chế độ | Trạng thái | Kept/Drop | Recall | Prec. | Rubric | Iter | Tokens | API/Wait | DLQ |",
            "|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|",
        ]
    )
    for r in all_results:
        recall = r.quality.get("defect_recall", "-") if r.quality else "-"
        prec = r.quality.get("precision_estimate", "-") if r.quality else "-"
        rscore = r.rubric.get("score", "-") if r.rubric else "-"
        dlq_flag = "Có" if r.dlq_reason else "Không"
        lines.append(
            f"| `{r.run_id}` | `{r.pr_id}` | `{r.mode}` | `{r.status}` | "
            f"{len(r.findings)}/{len(r.dropped_findings)} | {recall} | {prec} | {rscore} | "
            f"{r.iterations_used} | {r.total_tokens} | {r.api_latency_s}s/{r.wait_s}s | {dlq_flag} |"
        )

    lines.extend(
        [
            "",
            "## 6. Đo phương sai lặp nhiều lượt (`n = 3` trials trên PR-04)",
            "",
            "| PR | Chế độ | Trials | Quality (mean ± std) | Min–Max | Recall (mean ± std) | Tokens (mean ± std) |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for v in variance:
        lines.append(
            f"| `{v['pr_id']}` | `{v['mode']}` | {v['trials']} | "
            f"{v['quality_mean']} ± {v['quality_std']} | {v['quality_min']}–{v['quality_max']} | "
            f"{v['recall_mean']} ± {v['recall_std']} | {v['tokens_mean']} ± {v['tokens_std']} |"
        )

    lines.extend(["", "## 7. Kết quả đã gộp và đối chiếu chéo 2 nhánh (`parallel_sectioning`)", ""])
    for r in all_results:
        if r.mode != "parallel_sectioning":
            continue
        rec = r.reconciliation or {}
        lines.append(f"### `{r.pr_id}` (`{r.run_id}`)")
        for f in r.findings:
            rel = f" (liên quan: {', '.join(f['related_ids'])})" if f.get("related_ids") else ""
            lines.append(f"- `{f['id']}` [{f['category']}/{f['severity']}] {f['title']}{rel}")
        for c in rec.get("severity_conflicts") or []:
            lines.append(f"- **Mâu thuẫn mức độ:** `{c['id']}` {c['from']} -> {c['to']} (so với {', '.join(c['against'])}). {c['reason']}.")
        for d in rec.get("cross_branch_duplicates") or []:
            lines.append(f"- **Bỏ trùng chéo nhánh:** `{d['id']}` trùng `{d['duplicate_of']}`. {d['reason']}.")
        for u in rec.get("untested_security_risks") or []:
            lines.append(f"- **Rủi ro chưa có test tương ứng:** `{u['id']}` {u['title']}")
        lines.append("")

    lines.extend(["", "## 8. Ghi nhận DLQ (`dlq.jsonl`)", ""])
    if not dlq_lines:
        lines.append("- Không có bản ghi DLQ.")
    else:
        for entry in dlq_lines:
            lines.append(
                f"- `{entry.get('run_id')}` | `{entry.get('pr_id')}` | stage=`{entry.get('stage')}` | "
                f"`{entry.get('reason') or entry.get('errors') or entry.get('error')}`"
            )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    if DEFAULT_DLQ_PATH.exists():
        DEFAULT_DLQ_PATH.unlink()

    changes = json.loads(CHANGES_PATH.read_text(encoding="utf-8"))
    live_results = []
    guard_results = []
    by_key = {}

    for pr in changes:
        print(f"=== {pr['id']}: single_pass ===")
        r_single = run_single_pass(pr)
        live_results.append(r_single)
        by_key[(pr["id"], "single_pass")] = r_single
        print(f"  status={r_single.status} quality={r_single.quality.get('composite_quality')} rubric={r_single.rubric.get('score')} tokens={r_single.total_tokens} api={r_single.api_latency_s}s wait={r_single.wait_s}s")

        print(f"=== {pr['id']}: parallel_sectioning (test || security) ===")
        r_par = run_parallel_sectioning(pr)
        live_results.append(r_par)
        by_key[(pr["id"], "parallel_sectioning")] = r_par
        print(f"  status={r_par.status} quality={r_par.quality.get('composite_quality')} rubric={r_par.rubric.get('score')} tokens={r_par.total_tokens} api={r_par.api_latency_s}s wait={r_par.wait_s}s eff={r_par.effective_parallel_latency_s}s")

        print(f"=== {pr['id']}: parallel_evaluator (capped loop) ===")
        r_eval = run_parallel_evaluator(
            pr,
            base_result=r_par,
            use_llm_judge_gate=(pr["id"] == "PR-04"),
            judge_min_overall=4.5,
        )
        live_results.append(r_eval)
        by_key[(pr["id"], "parallel_evaluator")] = r_eval
        print(f"  status={r_eval.status} quality={r_eval.quality.get('composite_quality')} tokens={r_eval.total_tokens} iter={r_eval.iterations_used} rubric={r_eval.rubric.get('score')}")

    # Live Refiner demo: chọn bản single_pass yếu nhất để chứng minh Refiner thật sự chạy & cải thiện.
    weakest_pr = min(changes[:3], key=lambda p: by_key[(p["id"], "single_pass")].rubric.get("score", 1.0))
    base_weak = by_key[(weakest_pr["id"], "single_pass")]
    print(f"=== Live Refiner demo: single_then_evaluator on {weakest_pr['id']} (base rubric={base_weak.rubric.get('score')}) ===")
    r_refined = run_parallel_evaluator(weakest_pr, base_result=base_weak, mode_name="single_then_evaluator")
    live_results.append(r_refined)
    print(f"  status={r_refined.status} quality={base_weak.quality.get('composite_quality')} -> {r_refined.quality.get('composite_quality')} iter={r_refined.iterations_used} tokens={base_weak.total_tokens} -> {r_refined.total_tokens}")

    # Live Voting demo trên PR-02 (k=3, min_votes=2)
    print("=== Live Voting demo: voting_security (k=3, min_votes=2) on PR-02 ===")
    r_vote = run_voting_security(changes[1], samples=3, min_votes=2)
    live_results.append(r_vote)
    print(f"  status={r_vote.status} consensus={len(r_vote.findings)} tokens={r_vote.total_tokens} eff={r_vote.effective_parallel_latency_s}s")

    # Live LLM-as-a-Judge so sánh single_pass vs parallel_evaluator trên PR-04
    pr4 = changes[3]
    print("=== Live LLM-as-a-Judge on PR-04 ===")
    judge_comparison = {
        "PR-04 single_pass": run_llm_judge(pr4, by_key[("PR-04", "single_pass")].findings),
        "PR-04 parallel_evaluator": run_llm_judge(pr4, by_key[("PR-04", "parallel_evaluator")].findings),
    }
    print("  judge:", json.dumps(judge_comparison, ensure_ascii=False))

    # Đo phương sai lặp: thêm 2 lượt trên PR-04 cho single_pass & parallel_sectioning (tổng n=3)
    variance_results = [by_key[("PR-04", "single_pass")], by_key[("PR-04", "parallel_sectioning")]]
    for trial in (2, 3):
        print(f"=== Variance trial {trial}/3 on PR-04 ===")
        rv_s = run_single_pass(pr4)
        rv_p = run_parallel_sectioning(pr4)
        variance_results.extend([rv_s, rv_p])
        print(f"  single={rv_s.quality.get('composite_quality')} par={rv_p.quality.get('composite_quality')}")

    print("=== Guard demo: evaluator_loop_cap (fault-injection) ===")
    r_cap = run_parallel_evaluator(changes[0], caller=_fault_inject_weak_caller, max_iterations=MAX_EVAL_ITERATIONS)
    guard_results.append(r_cap)

    print("=== Guard demo: input_gate_fail ===")
    r_bad = run_single_pass({"id": "PR-BAD", "title": "", "code": ""})
    guard_results.append(r_bad)

    summary = summarize_quality_vs_cost(live_results)
    variance = summarize_variance(variance_results)
    pricing_info = get_pricing_info(MODEL)
    all_results = live_results + variance_results[2:] + guard_results
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")

    dlq_lines = []
    if DEFAULT_DLQ_PATH.exists():
        for line in DEFAULT_DLQ_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip():
                dlq_lines.append(json.loads(line))

    RESULT_PATH.write_text(
        json.dumps(
            {
                "timestamp": ts,
                "model": MODEL,
                "pricing_info": pricing_info,
                "gap_seconds": GAP_SECONDS,
                "summary": summary,
                "variance": variance,
                "llm_judge": judge_comparison,
                "results": [r.to_dict() for r in all_results],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    LOG_PATH.write_text(
        _render_markdown(all_results, summary, variance, pricing_info, judge_comparison, r_vote, (base_weak, r_refined), dlq_lines, ts),
        encoding="utf-8",
    )
    print(f"\nĐã lưu: {RESULT_PATH.name}, {LOG_PATH.name}, {DEFAULT_DLQ_PATH.name}")


if __name__ == "__main__":
    main()
