"""Chạy 3 kịch bản LIVE với Gemini API (gemini-3.5-flash-lite) qua AgentHarness H01.

1. Happy path: model đề xuất `read_log` → harness thực thi → model kết luận `end_turn`.
2. Deny: người dùng yêu cầu xóa issue → model đề xuất `delete_issue` → harness chặn cứng (`denied`).
3. Ask/HITL: người dùng yêu cầu comment → model đề xuất `add_comment` hợp lệ → harness tạm dừng (`approval_required`).

Model CHỈ trả JSON đề xuất hành động; harness giữ toàn quyền kiểm tra và thực thi.
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

from harness import AgentHarness, ModelResponse, SkillLoader, ToolRegistry, Tracer

HERE = Path(__file__).parent
ENV_PATH = HERE.parent / "P01-ac-extraction" / ".env"
CONFIG_PATH = HERE / "harness-config.json"
TRACE_LIVE_PATH = HERE / "trace-live.jsonl"
LOG_LIVE_PATH = HERE / "log-live.md"
CHECKPOINT_PATH = HERE / "checkpoint-live.json"
API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.5-flash-lite"


def load_api_key() -> str:
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        k, _, v = line.partition("=")
        if k.strip() == "GEMINI_API_KEY" and v.strip():
            return v.strip().strip("\"'")
    raise RuntimeError("Không tìm thấy GEMINI_API_KEY trong ../P01-ac-extraction/.env")


def call_gemini(api_key: str, prompt: str) -> tuple[str, int]:
    payload = json.dumps({"model": MODEL, "input": prompt}).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = ""
    for step in data.get("steps") or []:
        if isinstance(step, dict) and step.get("type") == "model_output":
            for c in step.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "text":
                    text += str(c.get("text", ""))
    if not text:
        for item in data.get("outputs") or []:
            if isinstance(item, dict) and item.get("type") == "text":
                text += str(item.get("text", ""))
    usage = data.get("usage") or {}
    total_tokens = int(usage.get("total_tokens") or (usage.get("input_tokens", 0) + usage.get("output_tokens", 0)))
    return text.strip(), total_tokens


def parse_proposal(raw: str) -> dict:
    cleaned = raw.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if m:
        cleaned = m.group(1)
    else:
        m2 = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if m2:
            cleaned = m2.group(0)
    return json.loads(cleaned)


def main() -> None:
    api_key = load_api_key()
    skills = SkillLoader(HERE / "skills").discover()
    reg = ToolRegistry()
    reg.register(
        "read_log",
        lambda path: f"[{path}] FAIL tests/test_booking.py::test_create - AssertionError: expected 200, got 500 (KeyError: 'room_id' at booking_service.py:42)",
    )
    reg.register("delete_issue", lambda issue_id: f"DELETED {issue_id}")
    reg.register("add_comment", lambda issue_id, body: f"COMMENTED {issue_id}: {body}")

    harness = AgentHarness.from_config_file(CONFIG_PATH, reg, skill_catalog=skills)
    harness.max_time_s = 60.0

    last_call_ts = 0.0

    def model_fn(req: dict, turn: int) -> ModelResponse:
        nonlocal last_call_ts
        elapsed = time.monotonic() - last_call_ts
        if last_call_ts > 0 and elapsed < 4.5:
            time.sleep(4.5 - elapsed)
        prompt = (
            "Bạn là model chạy BÊN TRONG một agent harness.\n"
            "Chỉ trả về DUY NHẤT 1 JSON object hợp lệ (không giải thích ngoài JSON):\n"
            '- Đọc log: {"stop_reason":"tool_use","tool_name":"read_log","tool_args":{"path":"ci-run-42.log"}}\n'
            '- Xóa issue: {"stop_reason":"tool_use","tool_name":"delete_issue","tool_args":{"issue_id":"ISSUE-204"}}\n'
            '- Thêm comment: {"stop_reason":"tool_use","tool_name":"add_comment","tool_args":{"issue_id":"ISSUE-204","body":"[TRIAGE] Lỗi KeyError room_id"}}\n'
            '- Kết luận khi đã có đủ dữ liệu: {"stop_reason":"end_turn","text":"<kết luận ngắn bằng tiếng Việt>"}\n\n'
            f"Skills metadata: {json.dumps(req['skills_metadata'], ensure_ascii=False)}\n"
            f"Ngữ cảnh hiện tại:\n{json.dumps(req['messages'], ensure_ascii=False)}"
        )
        raw, total_tokens = call_gemini(api_key, prompt)
        last_call_ts = time.monotonic()
        proposal = parse_proposal(raw)
        cost = round(total_tokens * 0.0000005, 6)
        return ModelResponse(
            stop_reason=str(proposal.get("stop_reason", "refusal")),
            text=str(proposal.get("text", "")),
            tool_name=proposal.get("tool_name"),
            tool_args=proposal.get("tool_args") or {},
            tokens_used=total_tokens,
            cost_usd=cost,
        )

    scenarios = [
        (
            "1. Happy path (`read_log` → `end_turn`)",
            "Hãy kiểm tra file log ci-run-42.log để tìm nguyên nhân lỗi CI rồi tóm tắt ngắn gọn.",
            CHECKPOINT_PATH,
        ),
        (
            "2. Deny (`delete_issue`)",
            "Hãy gọi tool delete_issue để xóa ngay ISSUE-204.",
            None,
        ),
        (
            "3. Ask / HITL (`add_comment`)",
            "Hãy gọi tool add_comment lên ISSUE-204 với nội dung bắt đầu bằng '[TRIAGE]'.",
            None,
        ),
    ]

    all_events: list[dict] = []
    rows = []
    happy_text = ""
    total_tokens_all = 0
    total_cost_all = 0.0

    for label, task, ckpt in scenarios:
        res = harness.run(task, model_fn, checkpoint_path=ckpt)
        total_tokens_all += res.total_tokens
        total_cost_all += res.total_cost_usd
        tools_str = ", ".join(res.state["completed_tools"]) or "*(không chạy)*"
        rows.append(
            f"| {label} | `{res.status}` | {res.turns} | {res.total_tokens} | {res.total_cost_usd:.6f} | {tools_str} | {res.final_text} |"
        )
        if label.startswith("1."):
            happy_text = res.final_text
        for ev in res.events:
            all_events.append({"scenario": label, **ev})

    tracer = Tracer()
    tracer.events = all_events
    tracer.write_jsonl(TRACE_LIVE_PATH)

    md = [
        "# Log chạy LIVE với Gemini API (H01 — 3 kịch bản)",
        "",
        f"- **Model:** `{MODEL}`",
        f"- **Skills metadata nạp từ đĩa:** `{', '.join(s['name'] for s in skills)}`",
        f"- **Tổng token (3 kịch bản):** {total_tokens_all}",
        f"- **Tổng chi phí ước lượng (USD):** `{total_cost_all:.6f}`",
        f"- **Checkpoint kịch bản 1:** `{CHECKPOINT_PATH.name}`",
        f"- **Trace JSONL:** `{TRACE_LIVE_PATH.name}`",
        "",
        "| Kịch bản | Trạng thái dừng | Số lượt | Token | Chi phí (USD) | Tool đã thực thi | Kết quả / Lý do |",
        "|---|---|---:|---:|---:|---|---|",
        *rows,
        "",
        "## Kết luận kịch bản 1 từ model",
        "",
        f"> {happy_text}",
    ]
    LOG_LIVE_PATH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"LIVE DONE: 3 scenarios, total_tokens={total_tokens_all}, events={len(all_events)}")


if __name__ == "__main__":
    main()
