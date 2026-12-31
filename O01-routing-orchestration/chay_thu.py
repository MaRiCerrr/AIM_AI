"""Chạy thực nghiệm O01: Simple Routing baseline vs Orchestrator-Workers trên 4 sự cố."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from evaluator import score_run
from orchestrator import MAX_CONCURRENCY, MAX_WORKERS, WORKER_MAX_STEPS, WORKER_TIMEOUT_S, run_orchestrator
from router import run_simple_routing

ROOT = Path(__file__).parent
INCIDENTS_FILE = ROOT / "incidents.json"
OUT_JSON = ROOT / "run-result.json"
OUT_MD = ROOT / "log-orchestration.md"


def format_markdown_report(records: list[dict]) -> str:
    lines: list[str] = [
        "# Log chạy thật O01 — Simple Routing vs Orchestrator-Workers",
        "",
        f"- Giới hạn cứng orchestrator: `MAX_WORKERS={MAX_WORKERS}`, `MAX_CONCURRENCY={MAX_CONCURRENCY}`, "
        f"`WORKER_TIMEOUT_S={int(WORKER_TIMEOUT_S)}s`, `WORKER_MAX_STEPS={WORKER_MAX_STEPS}`",
        "- Cấm đệ quy: `orchestrator` không nằm trong `ALLOWED_SUBSYSTEMS`.",
        "",
        "## 1. Bảng so sánh tổng hợp (4 sự cố)",
        "",
        "| Sự cố | Loại | Pattern | Subsystems đã kiểm | Worker | Recall sub | Recall ev | KW hit | Grounding | Tokens | Thời gian (s) | Đạt |",
        "|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---|",
    ]
    for rec in records:
        for key in ("routing_score", "orchestrator_score"):
            s = rec[key]
            pat = "routing" if key == "routing_score" else "orchestrator"
            subs = ", ".join(s["investigated_subsystems"])
            ok = "PASS" if s["passed"] else "FAIL"
            g = "OK" if s["grounding_ok"] else "WARN"
            lines.append(
                f"| `{s['incident_id']}` | `{s['type']}` | `{pat}` | `{subs}` | "
                f"{s['workers_spawned']} | {s['subsystem_recall']:.2f} | {s['evidence_recall']:.2f} | "
                f"{s['keyword_hit_rate']:.2f} | {g} | {s['total_tokens']} | {s['latency_s']:.2f} | {ok} |"
            )

    r_tok = sum(r["routing_score"]["total_tokens"] for r in records)
    o_tok = sum(r["orchestrator_score"]["total_tokens"] for r in records)
    r_pass = sum(1 for r in records if r["routing_score"]["passed"])
    o_pass = sum(1 for r in records if r["orchestrator_score"]["passed"])
    ratio = round(o_tok / r_tok, 2) if r_tok else 0.0
    lines.extend(
        [
            "",
            f"- **Simple Routing:** đạt `{r_pass}/{len(records)}` sự cố, tổng `{r_tok}` token.",
            f"- **Orchestrator-Workers:** đạt `{o_pass}/{len(records)}` sự cố, tổng `{o_tok}` token (`{ratio}x` so với routing).",
            "",
            "## 2. Log chi tiết một lần chia việc cho nhiều worker",
            "",
        ]
    )

    for rec in records:
        o = rec["orchestrator"]
        if o["workers_spawned"] < 2:
            continue
        lines.extend(
            [
                f"### {o['incident_id']} — {rec['title']}",
                f"- **Mode:** `{o['plan']['mode']}` | **Peak concurrency:** `{o['peak_concurrency']}` (trần `{o['limits']['max_concurrency']}`) | "
                f"**Workers:** `{o['workers_spawned']}/{o['limits']['max_workers']}`",
                f"- **Lý do điều phối:** {o['plan']['justification']}",
            ]
        )
        if o["guard_notes"]:
            lines.append(f"- **Guard notes:** {'; '.join(o['guard_notes'])}")
        lines.append("")
        lines.append("**Kết quả từng worker:**")
        for w in o["worker_results"]:
            lines.append(
                f"- `{w['worker_id']}` (`{w['subsystem']}`, status=`{w['status']}`, severity=`{w['severity']}`, "
                f"tokens=`{w['tokens']}`, latency=`{w['latency_s']}s`): {w['summary']}"
            )
            for f in w.get("findings") or []:
                lines.append(f"  - `[{f['evidence_ref']}]` {f['claim']}")
        syn = o["synthesis"]
        lines.extend(
            [
                "",
                f"**Tổng hợp nguyên nhân gốc:** {syn.get('root_cause', '')}",
                f"- **Hệ thống bị ảnh hưởng:** `{', '.join(syn.get('impacted_subsystems') or [])}`",
                f"- **Subtask lỗi:** `{syn.get('failed_subtasks') or []}`",
                f"- **Kiểm tra truy vết (grounding):** `ok={o['grounding']['grounding_ok']}`, "
                f"`claims={o['grounding']['claim_count']}`, `bad={len(o['grounding']['bad_claims'])}`",
                "",
            ]
        )
    return "\n".join(lines)


def main() -> int:
    incidents = json.loads(INCIDENTS_FILE.read_text(encoding="utf-8"))
    records: list[dict] = []
    for inc in incidents:
        print(f"=== {inc['id']}: {inc['title']} ===", flush=True)
        r_res = run_simple_routing(inc)
        r_score = score_run(inc, r_res)
        print(
            f"  [routing]      subs={r_score['investigated_subsystems']} "
            f"recall={r_score['subsystem_recall']} kw={r_score['keyword_hit_rate']} "
            f"tok={r_score['total_tokens']} pass={r_score['passed']}",
            flush=True,
        )

        o_res = run_orchestrator(inc)
        o_score = score_run(inc, o_res)
        print(
            f"  [orchestrator] subs={o_score['investigated_subsystems']} "
            f"workers={o_score['workers_spawned']} recall={o_score['subsystem_recall']} "
            f"kw={o_score['keyword_hit_rate']} ground={o_score['grounding_ok']} "
            f"tok={o_score['total_tokens']} pass={o_score['passed']}",
            flush=True,
        )
        records.append(
            {
                "incident_id": inc["id"],
                "title": inc["title"],
                "routing": r_res,
                "routing_score": r_score,
                "orchestrator": o_res,
                "orchestrator_score": o_score,
            }
        )

    OUT_JSON.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_MD.write_text(format_markdown_report(records), encoding="utf-8")
    print(f"\nĐã lưu: {OUT_JSON.name} và {OUT_MD.name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
