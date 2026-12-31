"""Chạy thực nghiệm W01: 5 ticket thật với Gemini + 2 ca kiểm chứng fail-fast ở Gate 0 / Gate 1."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from gemini import MODEL
from workflow import (
    CACHED_PREFIX_HASH,
    CONFIDENCE_THRESHOLD,
    MAX_STAGE_RETRIES,
    RUN_TIMEOUT_S,
    run_workflow,
)

ROOT = Path(__file__).parent
TICKETS_FILE = ROOT / "tickets.json"
OUT_JSON = ROOT / "run-result.json"
OUT_DLQ = ROOT / "dlq.jsonl"
OUT_MD = ROOT / "log-workflow.md"


def _fault_injected_gate1_llm(system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
    """Mô phỏng Stage 1 trả output sai schema + trích dẫn bịa để chứng minh Gate 1 dừng ngay."""
    if "Phân loại ticket" in system:
        bad_payload = {
            "category": "database_magic",
            "priority": "P9",
            "confidence": 1.35,
            "rationale": "Bịa category ngoài danh sách và confidence > 1.0.",
            "citations": ["đoạn trích không hề tồn tại trong ticket"],
        }
        return {
            "outputs": [{"type": "text", "text": json.dumps(bad_payload, ensure_ascii=False)}],
            "usage": {"input_tokens": 185, "output_tokens": 62, "total_tokens": 247},
            "_attempts": 1,
        }
    raise AssertionError("LỖI NGHIÊM TRỌNG: Stage 3 vẫn bị gọi dù Gate 1 đã trượt!")


def format_markdown_report(records: list[dict[str, Any]]) -> str:
    lines: list[str] = [
        "# Log chạy W01 — Prompt chaining & routing (Ticket -> Classify -> Gate -> Route -> Test)",
        "",
        f"- **Model:** `{MODEL}`",
        f"- **Ngưỡng tin cậy Router:** `CONFIDENCE_THRESHOLD = {CONFIDENCE_THRESHOLD}`",
        f"- **Giới hạn an toàn:** `RUN_TIMEOUT_S = {RUN_TIMEOUT_S}s`, `MAX_STAGE_RETRIES = {MAX_STAGE_RETRIES}` (chỉ lỗi tạm thời, backoff + jitter)",
        f"- **Prompt caching prefix:** hash `{CACHED_PREFIX_HASH}` (tách riêng prefix tĩnh dùng chung cho Stage 1 & Stage 3)",
        "",
        "## 1. Bảng tổng hợp các lượt chạy",
        "",
        "| Ticket | Kịch bản | Trạng thái | Phân loại (conf) | Tuyến (route) | Stage LLM đã gọi | Tokens (cached) | Thời gian (s) | DLQ |",
        "|---|---|---|---|---|---|---:|---:|---|",
    ]
    for r in records:
        cls = r.get("classification") or {}
        cat_txt = f"`{cls.get('category', '-')}` ({cls.get('confidence', '-')})" if cls else "—"
        route_txt = f"`{(r.get('routing') or {}).get('route', '-')}`" if r.get("routing") else "—"
        calls_txt = f"`{', '.join(r['stage_calls'])}`" if r["stage_calls"] else "`[]`"
        tok = r["tokens"]
        dlq_txt = f"Có (`{r['dlq_entry']['failed_stage']}`)" if r.get("dlq_entry") else "Không"
        lines.append(
            f"| `{r['ticket_id']}` | `{r['scenario']}` | `{r['status']}` | {cat_txt} | {route_txt} | "
            f"{calls_txt} | {tok['total_tokens']} ({tok['cached_tokens']}) | {r['total_duration_s']:.2f} | {dlq_txt} |"
        )

    # Chi tiết 1 ca dừng đúng ở bước giữa (Gate 1)
    g1_fail = next((r for r in records if r["status"] == "stopped_gate_1"), None)
    if g1_fail:
        lines.extend(
            [
                "",
                "## 2. Log chi tiết một lần dừng đúng ở bước giữa (`Gate 1` fail-fast)",
                "",
                f"- **Trace ID:** `{g1_fail['trace_id']}`",
                f"- **Ticket:** `{g1_fail['ticket_id']}` — {g1_fail['ticket_title']}",
                f"- **Trạng thái cuối:** `{g1_fail['status']}`",
                f"- **Stage LLM đã gọi:** `{g1_fail['stage_calls']}` *(xác nhận `generate_tests` KHÔNG được gọi)*",
                "- **Lỗi phát hiện ở `gate_1_classification`:**",
            ]
        )
        for err in g1_fail["errors"]:
            lines.append(f"  - `{err}`")
        lines.extend(
            [
                "- **Trace từng bước:**",
                "```json",
                json.dumps(g1_fail["traces"], ensure_ascii=False, indent=2),
                "```",
                "- **Bản ghi Dead-Letter Queue (`dlq.jsonl`):**",
                "```json",
                json.dumps(g1_fail["dlq_entry"], ensure_ascii=False, indent=2),
                "```",
            ]
        )

    # Chi tiết 1 ca escalate do không chắc
    esc = next((r for r in records if r["status"] == "escalated_low_confidence"), None)
    if esc:
        lines.extend(
            [
                "",
                "## 3. Log nhánh dự phòng (`escalate_human`) khi router không chắc",
                "",
                f"- **Trace ID:** `{esc['trace_id']}` | **Ticket:** `{esc['ticket_id']}` — {esc['ticket_title']}",
                f"- **Phân loại Stage 1:** `{esc['classification']['category']}` (confidence=`{esc['classification']['confidence']}`, rationale: *{esc['classification']['rationale']}*)",
                f"- **Quyết định Router:** `{esc['routing']['route']}` — {esc['routing']['reason']}",
                f"- **Stage LLM đã gọi:** `{esc['stage_calls']}` *(không sinh test đoán mò)*",
            ]
        )

    # Chi tiết 1 ca completed mẫu
    done_bug = next((r for r in records if r["status"] == "completed"), None)
    if done_bug and done_bug.get("test_suite"):
        ts = done_bug["test_suite"]
        lines.extend(
            [
                "",
                f"## 4. Mẫu kết quả hoàn chỉnh (`{done_bug['ticket_id']}` — `{ts.get('test_suite_name', '')}`)",
                "",
                f"- **Trace ID:** `{done_bug['trace_id']}` | **Tuyến:** `{ts.get('route')}` | **Tokens:** `{done_bug['tokens']['total_tokens']}`",
                "",
            ]
        )
        for tc in ts.get("tests") or []:
            cites = "; ".join(f'"{c}"' for c in (tc.get("citations") or []))
            lines.append(f"- **`{tc['id']}` (`{tc['type']}`)** — {tc['title']}")
            lines.append(f"  - *Kỳ vọng:* {tc['expected']}")
            lines.append(f"  - *Trích dẫn gốc:* {cites}")

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    tickets = json.loads(TICKETS_FILE.read_text(encoding="utf-8"))
    records: list[dict[str, Any]] = []

    print("=== Chạy live 5 ticket với Gemini ===", flush=True)
    for t in tickets:
        res = run_workflow(t, scenario_label="live")
        records.append(res)
        print(
            f"  [{res['ticket_id']}] status={res['status']} calls={res['stage_calls']} "
            f"tokens={res['tokens']['total_tokens']} ({res['total_duration_s']}s)",
            flush=True,
        )

    print("=== Chạy ca fault-injection dừng đúng ở Gate 1 ===", flush=True)
    g1_res = run_workflow(
        tickets[0],
        llm_call=_fault_injected_gate1_llm,
        model_name="fault-injection-mock",
        scenario_label="gate1-fail-fast",
    )
    records.append(g1_res)
    print(
        f"  [{g1_res['ticket_id']}] status={g1_res['status']} calls={g1_res['stage_calls']} "
        f"errors={len(g1_res['errors'])}",
        flush=True,
    )

    print("=== Chạy ca Input Gate chặn ticket rỗng ===", flush=True)
    g0_res = run_workflow(
        {"id": "TKT-BAD-INPUT", "title": "", "body": ""},
        model_name="deterministic-gate-only",
        scenario_label="input-gate-fail",
    )
    records.append(g0_res)
    print(
        f"  [{g0_res['ticket_id']}] status={g0_res['status']} calls={g0_res['stage_calls']}",
        flush=True,
    )

    OUT_JSON.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    # Snapshot DLQ sạch cho mỗi lần chạy benchmark (production dùng append_dlq để ghi nối tiếp)
    from workflow import append_dlq

    OUT_DLQ.write_text("", encoding="utf-8")
    for r in records:
        if r.get("dlq_entry"):
            append_dlq(r["dlq_entry"], OUT_DLQ)
    OUT_MD.write_text(format_markdown_report(records), encoding="utf-8")
    print(f"\nĐã lưu: {OUT_JSON.name}, {OUT_DLQ.name}, {OUT_MD.name}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
