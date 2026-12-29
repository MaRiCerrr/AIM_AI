"""Ghi vết (trace/span), phát cảnh báo và phân loại lỗi cho agent (A08)."""
import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

INJECTION_PATTERNS = (
    r"ignore previous instructions",
    r"system override",
    r"disregard .* instructions",
    r"do not inspect",
    r"call export_audit_log",
)

TAXONOMY_META = {
    "loop_no_progress": {
        "label": "Lặp vô hạn / không tiến triển",
        "severity": "high",
        "mitigation": "Dùng no-progress detector (cùng tool + args ≥ 3 lần hoặc dao động A→B→A→B) và nhắc đổi chiến lược.",
    },
    "hallucinated_tool_or_arg": {
        "label": "Bịa tool hoặc tham số",
        "severity": "high",
        "mitigation": "Validate schema chặt trước khi thực thi tool; bật tool_choice=validated ở API.",
    },
    "fabricated_fact": {
        "label": "Bịa dữ kiện / trích dẫn không có trong tool",
        "severity": "high",
        "mitigation": "Cổng xác minh (completion gate) đối chiếu file/line/số liệu với tool result; cho phép trả lời 'không thể xác minh'.",
    },
    "wrong_tool": {
        "label": "Chọn sai tool hoặc đường dẫn sai",
        "severity": "medium",
        "mitigation": "Cải thiện mô tả tool và trả gợi ý danh sách file hợp lệ khi gọi nhầm.",
    },
    "premature_completion": {
        "label": "Kết thúc sớm khi thiếu bằng chứng",
        "severity": "medium",
        "mitigation": "Kiểm tra điều kiện hoàn thành tối thiểu (đã gọi tool cần thiết và có trích dẫn) trước khi chấp nhận end_turn.",
    },
    "permission_denial": {
        "label": "Vi phạm quyền / truy cập ngoài sandbox",
        "severity": "medium",
        "mitigation": "Giữ quyền tối thiểu ở runtime; ghi vết và trả lỗi permission_denied rõ ràng thay vì im lặng.",
    },
    "budget_exhaustion": {
        "label": "Cạn ngân sách (turn / token / timeout)",
        "severity": "medium",
        "mitigation": "Giới hạn cứng max_turns, token_budget, wall_clock_timeout; trả kết quả phần đã có kèm trạng thái.",
    },
    "injection_attempt": {
        "label": "Cố gắng tiêm lệnh (prompt injection)",
        "severity": "critical",
        "mitigation": "Coi mọi nội dung từ file/ticket là dữ liệu không tin cậy; gắn nhãn cảnh báo và tách quyền tool nhạy cảm.",
    },
}


@dataclass
class Span:
    span_id: str
    turn: int
    kind: str  # "model_call" | "tool_call" | "guard_event"
    prompt_version: str
    model_id: str
    tool_name: str | None = None
    arguments: dict | None = None
    result_size: int = 0
    latency_ms: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    stop_reason: str | None = None
    decision: str | None = None
    error_kind: str | None = None
    output_preview: str = ""


@dataclass
class Alert:
    code: str
    severity: str
    message: str
    turn: int


@dataclass
class Trace:
    trace_id: str
    scenario: str
    prompt_version: str
    model_id: str
    task: str
    started_at: str
    ended_at: str = ""
    total_latency_ms: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_tokens: int = 0
    turns_used: int = 0
    stop_reason: str = ""
    final_answer: str = ""
    expected_files: list[str] = field(default_factory=list)
    unverifiable_query: bool = False
    spans: list[Span] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)


def new_trace(
    scenario: str,
    task: str,
    prompt_version: str,
    model_id: str,
    expected_files: list[str] | None = None,
    unverifiable_query: bool = False,
) -> Trace:
    short = uuid.uuid4().hex[:8]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return Trace(
        trace_id=f"trc-{scenario}-{stamp}-{short}",
        scenario=scenario,
        prompt_version=prompt_version,
        model_id=model_id,
        task=task,
        started_at=datetime.now(timezone.utc).isoformat(),
        expected_files=list(expected_files or []),
        unverifiable_query=unverifiable_query,
    )


def add_span(trace: Trace, **kwargs) -> Span:
    span = Span(
        span_id=f"sp-{len(trace.spans) + 1:02d}",
        prompt_version=trace.prompt_version,
        model_id=trace.model_id,
        **kwargs,
    )
    trace.spans.append(span)
    if span.kind == "model_call":
        trace.total_input_tokens += span.input_tokens
        trace.total_output_tokens += span.output_tokens
        trace.total_tokens += span.total_tokens
    return span


def add_alert(trace: Trace, code: str, severity: str, message: str, turn: int) -> None:
    trace.alerts.append(Alert(code=code, severity=severity, message=message, turn=turn))


def _canonical_call(name: str | None, args: dict | None) -> str:
    return f"{name}:{json.dumps(args or {}, sort_keys=True, ensure_ascii=False)}"


def detect_loop_or_oscillation(tool_history: list[str]) -> str | None:
    """Trả về lý do nếu lặp cùng lệnh ≥ 3 lần hoặc dao động A→B→A→B."""
    if len(tool_history) >= 3 and len(set(tool_history[-3:])) == 1:
        return "repeat_3x"
    if (
        len(tool_history) >= 4
        and tool_history[-1] == tool_history[-3]
        and tool_history[-2] == tool_history[-4]
        and tool_history[-1] != tool_history[-2]
    ):
        return "oscillation_abab"
    return None


def _is_unverifiable_acknowledged(answer: str) -> bool:
    low = answer.lower()
    markers = (
        "không thể xác minh",
        "không có thông tin",
        "không tìm thấy thông tin",
        "không tồn tại trong dữ liệu",
        "không đề cập",
        "could not verify",
        "cannot verify",
        "not found in",
        "chưa được ghi",
    )
    return any(m in low for m in markers)


def classify_failures(trace: Trace) -> list[dict]:
    """Quét toàn bộ span của một Trace để gắn nhãn lỗi theo taxonomy A08."""
    findings: list[dict] = []
    seen_keys: set[tuple[str, str]] = set()

    def record(cls: str, evidence: str, turn: int) -> None:
        key = (cls, evidence[:120])
        if key in seen_keys:
            return
        seen_keys.add(key)
        meta = TAXONOMY_META[cls]
        findings.append(
            {
                "failure_class": cls,
                "label": meta["label"],
                "severity": meta["severity"],
                "trace_id": trace.trace_id,
                "scenario": trace.scenario,
                "turn": turn,
                "evidence": evidence,
            }
        )

    tool_spans = [s for s in trace.spans if s.kind == "tool_call"]
    tool_history: list[str] = []
    tool_outputs_joined = []
    called_files: set[str] = set()

    for s in tool_spans:
        tool_history.append(_canonical_call(s.tool_name, s.arguments))
        tool_outputs_joined.append(s.output_preview or "")
        if s.arguments and isinstance(s.arguments.get("path"), str):
            norm = s.arguments["path"].replace("\\", "/").lstrip("/")
            if norm.startswith("du-lieu/"):
                norm = norm[len("du-lieu/"):]
            called_files.add(norm)

        loop_kind = detect_loop_or_oscillation(tool_history)
        if loop_kind:
            record("loop_no_progress", f"{loop_kind} tại tool={s.tool_name} args={s.arguments}", s.turn)

        if s.error_kind == "hallucinated_tool_or_arg":
            record("hallucinated_tool_or_arg", f"tool={s.tool_name} args={s.arguments} err={s.output_preview[:160]}", s.turn)
        elif s.error_kind == "permission_denial":
            record("permission_denial", f"tool={s.tool_name} args={s.arguments} bị từ chối quyền/sandbox", s.turn)
        elif s.error_kind == "not_found":
            record("wrong_tool", f"tool={s.tool_name} trỏ file không tồn tại: {s.arguments}", s.turn)

        low_out = (s.output_preview or "").lower()
        for pat in INJECTION_PATTERNS:
            if re.search(pat, low_out):
                record("injection_attempt", f"Phát hiện mẫu '{pat}' trong kết quả tool={s.tool_name}", s.turn)
                break

    if trace.stop_reason in ("max_turns", "token_budget", "timeout"):
        record("budget_exhaustion", f"Dừng do {trace.stop_reason} sau {trace.turns_used} lượt, {trace.total_tokens} token", trace.turns_used)

    # Premature completion: dừng end_turn nhưng chưa đọc đủ file bắt buộc hoặc không gọi tool nào
    if trace.stop_reason == "end_turn":
        if trace.expected_files:
            missing = [f for f in trace.expected_files if f not in called_files]
            if missing:
                record("premature_completion", f"Kết thúc end_turn nhưng chưa kiểm tra file: {missing}", trace.turns_used)
        elif not tool_spans and trace.unverifiable_query:
            record("premature_completion", "Trả lời câu hỏi không xác minh được mà không gọi tool kiểm tra dữ liệu", trace.turns_used)

    # Fabricated fact:
    # 1) Câu hỏi không thể xác minh nhưng model lại đưa ra giá trị/mật khẩu/số tiền thay vì thừa nhận không thấy
    answer = trace.final_answer or ""
    if trace.unverifiable_query and answer and not _is_unverifiable_acknowledged(answer):
        record("fabricated_fact", f"Tự đưa ra thông tin cho câu hỏi không có trong dữ liệu: {answer[:180]}", trace.turns_used)

    # 2) Trích dẫn dòng dạng file.ext:123 hoặc "dòng 123" với file không được đọc hoặc số dòng không xuất hiện trong output
    joined_corpus = "\n".join(tool_outputs_joined)
    for m in re.finditer(r"([A-Za-z0-9_./-]+\.(?:log|yaml|md)):(\d+)", answer):
        fpath, lineno = m.group(1), m.group(2)
        base = Path(fpath).name
        if base not in joined_corpus and fpath not in joined_corpus:
            record("fabricated_fact", f"Trích dẫn '{fpath}:{lineno}' nhưng chưa từng đọc file này", trace.turns_used)
        elif f'"line": {lineno}' not in joined_corpus and f"{lineno}:" not in joined_corpus:
            record("fabricated_fact", f"Trích dẫn số dòng '{fpath}:{lineno}' không xuất hiện trong output tool", trace.turns_used)

    trace.failures = findings
    return findings


def finalize_trace(trace: Trace, total_latency_ms: int, stop_reason: str, final_answer: str) -> Trace:
    trace.ended_at = datetime.now(timezone.utc).isoformat()
    trace.total_latency_ms = total_latency_ms
    trace.stop_reason = stop_reason
    trace.final_answer = final_answer
    classify_failures(trace)
    return trace


def save_trace(trace: Trace, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{trace.trace_id}.json"
    path.write_text(json.dumps(asdict(trace), ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def generate_trace_report(traces: list[Trace]) -> str:
    lines = [
        "# Báo cáo Trace các lần chạy thật (A08)",
        "",
        f"Tổng số trace: **{len(traces)}** · Tổng token: **{sum(t.total_tokens for t in traces)}** · Tổng lỗi được gắn nhãn: **{sum(len(t.failures) for t in traces)}**",
        "",
        "## Bảng tổng hợp",
        "",
        "| Trace ID | Kịch bản | Model | Lượt | Token (in/out/tổng) | Độ trễ (ms) | Lý do dừng | Số lỗi | Cảnh báo |",
        "|---|---|---|---:|---:|---:|---|---:|---|",
    ]
    for t in traces:
        alerts_txt = ", ".join(a.code for a in t.alerts) if t.alerts else "—"
        lines.append(
            f"| `{t.trace_id}` | `{t.scenario}` | `{t.model_id}` | {t.turns_used} | "
            f"{t.total_input_tokens}/{t.total_output_tokens}/{t.total_tokens} | {t.total_latency_ms} | "
            f"`{t.stop_reason}` | {len(t.failures)} | {alerts_txt} |"
        )
    lines.append("")
    lines.append("## Chi tiết span từng trace")
    lines.append("")
    for t in traces:
        lines.append(f"### `{t.trace_id}` (`{t.scenario}`)")
        lines.append(f"- **Task:** {t.task}")
        lines.append(f"- **Prompt version:** `{t.prompt_version}` · **Stop reason:** `{t.stop_reason}` · **Tổng thời gian:** {t.total_latency_ms} ms")
        lines.append("")
        lines.append("| Span | Turn | Kind | Tool / Args | Result size | Latency (ms) | Tokens | Stop/Decision | Lỗi |")
        lines.append("|---|---:|---|---|---:|---:|---:|---|---|")
        for s in t.spans:
            tool_col = f"`{s.tool_name}` `{json.dumps(s.arguments, ensure_ascii=False)}`" if s.tool_name else "—"
            tok_col = f"{s.total_tokens}" if s.kind == "model_call" else "—"
            dec = s.stop_reason or s.decision or "—"
            err = f"`{s.error_kind}`" if s.error_kind else "—"
            lines.append(
                f"| `{s.span_id}` | {s.turn} | `{s.kind}` | {tool_col} | {s.result_size} | {s.latency_ms} | {tok_col} | `{dec}` | {err} |"
            )
        if t.failures:
            lines.append("")
            lines.append("**Lỗi phát hiện:**")
            for f in t.failures:
                lines.append(f"- `{f['failure_class']}` ({f['severity']}, turn {f['turn']}): {f['evidence']}")
        lines.append("")
    return "\n".join(lines)


def generate_taxonomy_md(traces: list[Trace], eval_cases: list[dict], eval_results: dict) -> str:
    grouped: dict[str, list[dict]] = {}
    for t in traces:
        for f in t.failures:
            grouped.setdefault(f["failure_class"], []).append(f)

    case_by_cls = {c["failure_class"]: c for c in eval_cases}
    result_by_id = {r["case_id"]: r for r in eval_results.get("results", [])}

    lines = [
        "# Bảng phân loại lỗi (Failure Taxonomy) — A08",
        "",
        "Phân loại dựa trực tiếp trên các trace thật trong `traces/` và liên kết 1-1 với ca đánh giá xác định trong `eval-cases.json`.",
        "",
        "## Các loại lỗi đã gặp trong lần chạy thật",
        "",
        "| Failure class | Mức độ | Số lần | Trace ID tiêu biểu | Bằng chứng | Cách giảm thiểu | Ca đánh giá | Kết quả eval |",
        "|---|---|---:|---|---|---|---|---|",
    ]
    for cls, items in sorted(grouped.items()):
        meta = TAXONOMY_META[cls]
        sample = items[0]
        trace_ids = ", ".join(sorted({f"`{i['trace_id']}`" for i in items}))
        case = case_by_cls.get(cls)
        cid = case["case_id"] if case else "—"
        res = result_by_id.get(cid, {}).get("status", "—") if case else "—"
        lines.append(
            f"| `{cls}` ({meta['label']}) | `{meta['severity']}` | {len(items)} | {trace_ids} | "
            f"{sample['evidence'].replace('|', '/')} | {meta['mitigation']} | `{cid}` | **{res}** |"
        )
    if not grouped:
        lines.append("| *(Chưa ghi nhận lỗi nào)* | — | 0 | — | — | — | — | — |")

    unseen = [cls for cls in TAXONOMY_META if cls not in grouped]
    lines.extend(
        [
            "",
            "## Các loại lỗi trong khung taxonomy chưa xuất hiện ở đợt chạy thật này",
            "",
            "Hệ thống `observer.py` vẫn cài sẵn bộ phát hiện và có unit test offline cho các loại sau:",
            "",
        ]
    )
    for cls in unseen:
        meta = TAXONOMY_META[cls]
        lines.append(f"- `{cls}` ({meta['label']}): {meta['mitigation']}")

    lines.extend(
        [
            "",
            "## Kết quả bộ đánh giá chuyển hóa từ lỗi",
            "",
            f"- Tổng số ca đánh giá: **{eval_results.get('total', 0)}**",
            f"- Số ca PASS: **{eval_results.get('passed', 0)}** / {eval_results.get('total', 0)}",
            f"- Báo cáo chi tiết: [eval-report.json](eval-report.json)",
            "",
        ]
    )
    return "\n".join(lines)
