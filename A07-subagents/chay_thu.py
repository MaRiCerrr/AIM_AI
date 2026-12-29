"""Chạy thật kịch bản điều tra sự cố BookRoom v2.4.1 bằng subagents và xuất log-giao-viec.md."""
import json
from pathlib import Path

from agent import run_coordinator
from tao_du_lieu import generate

HERE = Path(__file__).resolve().parent
DATA = HERE / "du-lieu"

TASK = (
    "Hệ thống BookRoom sau khi deploy bản 2.4.1 gặp lỗi 503 ở API và job đặt phòng bị dead-letter. "
    "Hãy điều tra hai file log độc lập trong `logs/` (`api-gateway.log` và `booking-worker.log`), "
    "sau đó đối chiếu nguyên nhân với `config.yaml` và `CHANGELOG.md` trong `repo/`. "
    "Tự kiểm chứng các dòng bằng chứng quan trọng nhất trước khi kết luận."
)


def _render_markdown(result: dict) -> str:
    lines: list[str] = []
    lines.append("# Log giao việc Subagents · Sự cố BookRoom v2.4.1\n")
    lines.append(f"- **Trạng thái:** `{result['status']}`")
    lines.append(f"- **Số lượt agent chính:** `{result['turns']}`")
    lines.append(f"- **Token agent chính:** input `{result['main_input_tokens']}` / output `{result['main_output_tokens']}`")

    sub_in = sum(r["input_tokens"] for b in result["delegations"] for r in b["results"])
    sub_out = sum(r["output_tokens"] for b in result["delegations"] for r in b["results"])
    raw_chars = sum(r["raw_tool_chars"] for b in result["delegations"] for r in b["results"])
    sum_chars = sum(r["summary_chars"] for b in result["delegations"] for r in b["results"])
    ratio = (1 - sum_chars / raw_chars) * 100 if raw_chars else 0.0

    lines.append(f"- **Tổng token các subagent (ngữ cảnh riêng):** input `{sub_in}` / output `{sub_out}`")
    lines.append(f"- **Dữ liệu tool thô bên trong subagent:** `{raw_chars}` ký tự → **tóm tắt trả về agent chính:** `{sum_chars}` ký tự (giảm **{ratio:.1f}%**)\n")

    lines.append("## Nhiệm vụ giao cho agent chính")
    lines.append(f"> {TASK}\n")

    lines.append("## Chi tiết các lần giao việc")
    for idx, batch in enumerate(result["delegations"], start=1):
        lines.append(f"\n### Đợt {idx} (lượt {batch['turn']}) · chế độ `{batch['mode']}` · thời gian `{batch['wall_ms']} ms`")
        for r in batch["results"]:
            lines.append(f"\n#### Task `{r['task_id']}` → subagent `{r['subagent']}` (depth `{r['depth']}`)")
            lines.append(f"- **Tool được phép:** `{', '.join(r['allowed_tools'])}`")
            lines.append(f"- **Cô lập ngữ cảnh:** `{r['context_isolated']}`")
            lines.append(f"- **Brief:** {r['brief']}")
            lines.append(f"- **Token subagent:** input `{r['input_tokens']}` / output `{r['output_tokens']}` | tool thô `{r['raw_tool_chars']}` ký tự → tóm tắt `{r['summary_chars']}` ký tự")
            lines.append(f"- **Tool calls bên trong subagent ({len(r['tool_trace'])}):**")
            for t in r["tool_trace"]:
                lines.append(f"  - Lượt {t['turn']}: `{t['tool']}({json.dumps(t['arguments'], ensure_ascii=False)})` → `{t['result_chars']}` ký tự, error=`{t['is_error']}`")
            lines.append(f"- **Kiểm schema:** `{'ĐẠT' if r['schema_ok'] else 'LỖI'}`" + (f" ({r['schema_errors']})" if r["schema_errors"] else ""))
            lines.append(f"- **Kiểm chứng trích dẫn bằng code:** `{'ĐẠT' if r['evidence_ok'] else 'LỖI'}`")
            for c in r["evidence_checks"]:
                status = "✓" if c["ok"] else "✗"
                lines.append(f"  - {status} `{c['scope']}/{c['file']}:{c['line']}` — {c['reason']}")
            lines.append("- **Kết quả rút gọn trả về agent chính:**")
            lines.append("```json")
            lines.append(json.dumps(r["summary"], ensure_ascii=False, indent=2) if r["summary"] is not None else r["raw_output"])
            lines.append("```")

    lines.append("\n## Agent chính tự kiểm chứng dòng bằng chứng (`verify_line`)")
    if result["verifications"]:
        for v in result["verifications"]:
            status = "✓" if v["ok"] else "✗"
            lines.append(f"- {status} Lượt {v['turn']}: `{v['scope']}/{v['file']}:{v['line']}` → `{v['line_text']}`")
    else:
        lines.append("- *(không gọi)*")

    lines.append("\n## Kết luận cuối của agent chính")
    lines.append(result["final"].strip() or "*(trống)*")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    if not (DATA / "logs" / "api-gateway.log").exists():
        generate()
    result = run_coordinator(TASK)
    (HERE / "run-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "log-giao-viec.md").write_text(_render_markdown(result), encoding="utf-8")
    print(f"Xong: status={result['status']}, turns={result['turns']}, delegations={len(result['delegations'])}, verifications={len(result['verifications'])}")


if __name__ == "__main__":
    main()
