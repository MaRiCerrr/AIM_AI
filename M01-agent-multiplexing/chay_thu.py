"""Chạy thật M01 với Gemini API: 3 phiên song song trên git worktree cô lập + baseline 1 agent."""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from gemini import MODEL, call_model
from orchestrator import run_parallel_multiplexing, run_single_agent_baseline


def _write_markdown_log(parallel, baseline, out_path):
    p_tok = parallel["usage"]
    b_tok = baseline["usage"]
    delta_tok = p_tok["total_tokens"] - b_tok["total_tokens"]
    ratio_tok = round(p_tok["total_tokens"] / b_tok["total_tokens"], 2) if b_tok["total_tokens"] else 0.0
    p_grades = parallel["grades"]
    b_grades = baseline["grades"]

    lines = [
        "# Log chạy thật M01 · Agent multiplexing",
        "",
        f"- **Thời điểm chạy:** `{datetime.now().isoformat(timespec='seconds')}`",
        f"- **Model:** `{MODEL}` (Interactions API, `store: false`)",
        f"- **Số phiên song song:** `{parallel['session_count']}` (giới hạn cứng `2–4`)",
        f"- **Xung đột file giữa các phiên:** `{len(parallel['collisions'])}` (`{parallel['collisions']}`)",
        "",
        "## 1. Các phiên song song & git branch cô lập",
        "",
        "| Phiên | Branch | File duy nhất được sửa | Input tokens | Output tokens | Total tokens | Model latency (s) | Wall (s) |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for s in parallel["sessions"]:
        u = s["usage"]
        files = ", ".join(f"`{f}`" for f in s["changed_files"])
        lines.append(
            f"| `{s['id']}` ({s['title']}) | `{s['branch']}` | {files} | "
            f"{u['input_tokens']} | {u['output_tokens']} | {u['total_tokens']} | "
            f"{s['model_latency_s']} | {s['wall_s']} |"
        )

    lines += [
        "",
        "## 2. Kết quả gộp branch vào `main` (tích hợp tuần tự)",
        "",
        "| Thứ tự | Branch | File trong merge | Xung đột |",
        "|---:|---|---|---|",
    ]
    for idx, m in enumerate(parallel["merges"], 1):
        files = ", ".join(f"`{f}`" for f in m["files"])
        conflict_text = "Không" if not m["conflict"] else "Có"
        lines.append(f"| {idx} | `{m['branch']}` | {files} | {conflict_text} |")

    lines += [
        "",
        "## 3. So sánh với baseline 1 agent chạy tuần tự (chung ngữ cảnh)",
        "",
        "| Chỉ số | 3 phiên song song (M01) | Baseline 1 agent tuần tự | Chênh lệch |",
        "|---|---:|---:|---|",
        f"| Input tokens | {p_tok['input_tokens']} | {b_tok['input_tokens']} | {p_tok['input_tokens'] - b_tok['input_tokens']:+d} |",
        f"| Output tokens | {p_tok['output_tokens']} | {b_tok['output_tokens']} | {p_tok['output_tokens'] - b_tok['output_tokens']:+d} |",
        f"| Total tokens | {p_tok['total_tokens']} | {b_tok['total_tokens']} | {delta_tok:+d} (`{ratio_tok}x`) |",
        f"| Tổng thời gian tường (wall) | {parallel['wall_s']}s | {baseline['wall_s']}s | {round(parallel['wall_s'] - baseline['wall_s'], 2):+.2f}s |",
        f"| Tổng độ trễ model (cộng dồn) | {parallel['sum_model_latency_s']}s | {round(sum(t['model_latency_s'] for t in baseline['tasks']), 2)}s | — |",
        f"| Unit test (deterministic) | {'Đạt' if p_grades['tests']['passed'] else 'Chưa đạt'} ({p_grades['tests']['tests_run']} test) | {'Đạt' if b_grades['tests']['passed'] else 'Chưa đạt'} ({b_grades['tests']['tests_run']} test) | — |",
        f"| Tài liệu API (điểm cấu trúc) | {p_grades['docs']['score']}/{p_grades['docs']['max_score']} | {b_grades['docs']['score']}/{b_grades['docs']['max_score']} | — |",
        f"| Review API (lỗi bắt được) | {p_grades['api_review']['issues_found']}/{p_grades['api_review']['issues_total']} | {b_grades['api_review']['issues_found']}/{b_grades['api_review']['issues_total']} | — |",
        "",
        "## 4. Chi tiết chấm xác định sau khi gộp (bản M01 song song)",
        "",
        f"- **Tests (`outputs/test_booking_api.py`):** passed=`{p_grades['tests']['passed']}`, ran=`{p_grades['tests']['tests_run']}`, returncode=`{p_grades['tests']['returncode']}`",
        f"- **Docs (`outputs/API_DOCS.md`):** passed=`{p_grades['docs']['passed']}`, missing_functions=`{p_grades['docs']['missing_functions']}`, missing_status_codes=`{p_grades['docs']['missing_status_codes']}`",
        f"- **API Review (`outputs/API_REVIEW.md`):** passed=`{p_grades['api_review']['passed']}`, matched=`{p_grades['api_review']['matched']}`",
        "",
        "> Ghi chú: Trong môi trường chạy cục bộ này, bộ gọi API có giãn nhịp `GAP_SECONDS=4.5s` để tránh lỗi giới hạn tốc độ (HTTP 429) của gói miễn phí, nên thời gian tường (`wall_s`) của 3 phiên song song bị ảnh hưởng một phần bởi khóa giãn nhịp dùng chung. Khi dùng API có quota song song đầy đủ, độ trễ tường sẽ tiến gần `max(latency)` của từng phiên.",
        "",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main():
    source_code = (ROOT / "api_service" / "booking_api.py").read_text(encoding="utf-8")
    print(f"Đang chạy M01 với model: {MODEL}")
    parallel = run_parallel_multiplexing(source_code, model_fn=call_model)
    print(
        f"Xong 3 phiên song song: wall={parallel['wall_s']}s, "
        f"tokens={parallel['usage']['total_tokens']}, "
        f"collisions={len(parallel['collisions'])}"
    )

    print("Đang chạy baseline 1 agent tuần tự (chung ngữ cảnh)...")
    baseline = run_single_agent_baseline(source_code, model_fn=call_model)
    print(
        f"Xong baseline: wall={baseline['wall_s']}s, "
        f"tokens={baseline['usage']['total_tokens']}"
    )

    # Save the 3 parallel session outputs to outputs/
    for rel, content in parallel["outputs"].items():
        dest = ROOT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")

    # Save baseline outputs for transparent, reproducible grading audit
    for rel, content in baseline["outputs"].items():
        dest = ROOT / "baseline_outputs" / Path(rel).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")

    summary = {
        "model": MODEL,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "parallel": {k: v for k, v in parallel.items() if k != "outputs"},
        "baseline": {k: v for k, v in baseline.items() if k != "outputs"},
    }
    (ROOT / "run-result.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _write_markdown_log(parallel, baseline, ROOT / "log-multiplexing.md")
    print("Đã ghi outputs/, run-result.json và log-multiplexing.md")


if __name__ == "__main__":
    main()
