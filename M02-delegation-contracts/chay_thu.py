"""Chạy thật M02 · Delegation contracts với 2 worker chuyên biệt (security + performance)."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path

from contracts import load_brief
from delegator import delegate_task
import gemini

HERE = Path(__file__).resolve().parent
BRIEFS_DIR = HERE / "briefs"
OUTPUTS_DIR = HERE / "outputs"


def _render_markdown_log(summary: dict) -> str:
    lines = [
        "# Log giao việc theo hợp đồng — M02 · Delegation contracts",
        "",
        f"- **Thời điểm chạy:** `{summary['run_at']}`",
        f"- **Run ID:** `{summary['run_id']}`",
        f"- **Model:** `{summary['model']}`",
        f"- **Topology:** `{summary['topology']}` (`delegation_depth_cap = 1`)",
        f"- **Tổng token (2 worker rút gọn):** `{summary['total_tokens']}` (`in={summary['total_input_tokens']}`, `out={summary['total_output_tokens']}`)",
        "",
        "## Bảng tổng hợp kết quả theo hợp đồng",
        "",
        "| Brief ID | Role | Trạng thái | Attempts | Turns | Tool calls | Tokens | Độ trễ | Hợp đồng | Bằng chứng | Độ phủ lỗi cài sẵn |",
        "|---|---|---|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for w in summary["workers"]:
        last = w["attempts"][-1] if w["attempts"] else {}
        cov = f"{w['coverage']['caught']}/{w['coverage']['total']}"
        lines.append(
            f"| `{w['brief_id']}` | `{w['role']}` | `{w['status']}` | {w['attempts_count']} | "
            f"{last.get('turns_used', 0)} | {last.get('tool_calls', 0)} | {w['total_tokens']} | "
            f"{w['total_latency_s']}s | {'Đạt' if w['contract_ok'] else 'Lỗi'} | "
            f"`{w['evidence_verified']}` | `{cov}` |"
        )

    for w in summary["workers"]:
        lines += [
            "",
            f"## {w['brief_id']} · `{w['role']}`",
            f"- **Trạng thái tích hợp:** `{w['status']}` (`brief_valid={w['brief_valid']}`)",
            f"- **File kết quả rút gọn:** [`outputs/{w['output_file']}`](outputs/{w['output_file']})",
            "- **Chi tiết các lần chạy (idempotent, không lưu full transcript):**",
        ]
        for a in w["attempts"]:
            lines.append(
                f"  - Attempt {a['attempt']} (`{a['idempotency_key']}`): "
                f"turns={a['turns_used']}, tool_calls={a['tool_calls']} ({', '.join(a['tool_names_used']) or 'none'}), "
                f"tokens={a['total_tokens']}, latency={a['latency_s']}s, stop_reason=`{a['stop_reason']}`, "
                f"contract_ok={a['contract_ok']}, evidence_ok={a['evidence_ok']}"
            )
            for err in a["errors"]:
                lines.append(f"    - Lỗi: {err}")
        lines.append("- **Xác minh bằng chứng nguyên văn (hallucination guard):**")
        for c in w["evidence_checks"]:
            mark = "Đạt" if c["verified"] else "Từ chối"
            lines.append(f"  - `{c['id']}` (`{c['file']}:{c['line_start']}-{c['line_end']}`): **{mark}** — {c['reason']}")
        if w["coverage"]["missed"]:
            missed_str = ", ".join(m["code"] for m in w["coverage"]["missed"])
            lines.append(f"- **Lỗi cài sẵn bị bỏ sót:** `{missed_str}`")
        else:
            lines.append(f"- **Lỗi cài sẵn:** bắt đủ `{w['coverage']['caught']}/{w['coverage']['total']}`.")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    OUTPUTS_DIR.mkdir(exist_ok=True)
    run_id = datetime.now().strftime("m02-%Y%m%d-%H%M%S")
    brief_files = [
        ("security_review.json", "security_review_result.json"),
        ("performance_review.json", "performance_review_result.json"),
    ]

    workers_summary: list[dict] = []
    for brief_name, out_name in brief_files:
        brief = load_brief(BRIEFS_DIR / brief_name)
        print(f"Đang giao việc {brief['brief_id']} ({brief['role']})...")
        result = delegate_task(brief, base_dir=HERE, run_id=run_id)
        (OUTPUTS_DIR / out_name).write_text(
            json.dumps(
                {
                    "brief_id": result["brief_id"],
                    "role": result["role"],
                    "status": result["status"],
                    "contract_ok": result["contract_ok"],
                    "evidence_ok": result["evidence_ok"],
                    "evidence_verified": result["evidence_verified"],
                    "coverage": result["coverage"],
                    "condensed_result": result["condensed_result"],
                    "evidence_checks": result["evidence_checks"],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        # run-result.json chỉ lưu telemetry rút gọn, không lưu full transcript hay copy lặp nội dung.
        compact = {k: v for k, v in result.items() if k != "condensed_result"}
        compact["output_file"] = out_name
        workers_summary.append(compact)
        print(
            f"  -> status={result['status']}, attempts={result['attempts_count']}, "
            f"evidence={result['evidence_verified']}, coverage={result['coverage']['caught']}/{result['coverage']['total']}, "
            f"tokens={result['total_tokens']}"
        )

    summary = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "run_id": run_id,
        "model": gemini.MODEL,
        "topology": "supervisor -> 2 isolated bounded workers (security-reviewer, performance-reviewer)",
        "delegation_depth_cap": 1,
        "total_tokens": sum(w["total_tokens"] for w in workers_summary),
        "total_input_tokens": sum(w["total_input_tokens"] for w in workers_summary),
        "total_output_tokens": sum(w["total_output_tokens"] for w in workers_summary),
        "workers": workers_summary,
    }
    (HERE / "run-result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "log-delegation.md").write_text(_render_markdown_log(summary), encoding="utf-8")
    print("Hoàn tất M02! Đã ghi outputs/, run-result.json và log-delegation.md.")


if __name__ == "__main__":
    main()
