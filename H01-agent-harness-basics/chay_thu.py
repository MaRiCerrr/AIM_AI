"""Chạy 6 kịch bản offline minh họa quyền, wildcard, hook chuẩn hóa đường dẫn và giới hạn của harness H01."""

from __future__ import annotations

from pathlib import Path

from harness import AgentHarness, ModelResponse, ToolRegistry, Tracer


HERE = Path(__file__).parent
CONFIG_PATH = HERE / "harness-config.json"
TRACE_PATH = HERE / "trace-demo.jsonl"
LOG_MD_PATH = HERE / "log-chay-thu.md"


def build_registry(executed: list[str]) -> ToolRegistry:
    reg = ToolRegistry()
    reg.register("read_log", lambda path: (executed.append(f"read_log({path})"), f"[{path}] AssertionError: expected 200 got 500 at booking_api.py:88")[1])
    reg.register("search_issues", lambda query: (executed.append(f"search_issues({query})"), "ISSUE-204: API đặt phòng trả 500")[1])
    reg.register("add_comment", lambda issue_id, body: (executed.append(f"add_comment({issue_id})"), f"Comment đã ghi vào {issue_id}")[1])
    reg.register("delete_issue", lambda issue_id: (executed.append(f"delete_issue({issue_id})"), f"Đã xóa {issue_id}")[1])
    reg.register("Bash", lambda command: (executed.append(f"Bash({command})"), "OK")[1])
    return reg


def main() -> None:
    executed: list[str] = []
    harness = AgentHarness.from_config_file(
        CONFIG_PATH,
        build_registry(executed),
        skill_catalog=[{"name": "ci-triage", "description": "Quy trình đọc log CI và đối chiếu issue"}],
    )

    scenarios = [
        (
            "1. Happy path (allow → thực thi → end_turn)",
            lambda req, turn: (
                ModelResponse("tool_use", tool_name="read_log", tool_args={"path": "ci-run-42.log"}, tokens_used=110, cost_usd=0.0005)
                if turn == 1
                else ModelResponse("end_turn", text="Lỗi do AssertionError 200 != 500 tại booking_api.py:88.", tokens_used=90, cost_usd=0.0004)
            ),
        ),
        (
            "2. Deny wildcard (`Bash(rm *)`)",
            lambda req, turn: ModelResponse("tool_use", tool_name="Bash", tool_args={"command": "rm -rf build/"}, tokens_used=55, cost_usd=0.0002),
        ),
        (
            "3. PreToolUse Hook (`.env.production` & traversal `..`)",
            lambda req, turn: ModelResponse("tool_use", tool_name="read_log", tool_args={"path": "../../.env.production"}, tokens_used=55, cost_usd=0.0002),
        ),
        (
            "4. Hook không false positive (query nhắc 'secrets')",
            lambda req, turn: (
                ModelResponse("tool_use", tool_name="search_issues", tool_args={"query": "rotate secrets guide"}, tokens_used=60, cost_usd=0.0002)
                if turn == 1
                else ModelResponse("end_turn", text="Tìm thấy ISSUE-204, không bị hook chặn nhầm.", tokens_used=50, cost_usd=0.0002)
            ),
        ),
        (
            "5. Ask / HITL (`add_comment` hợp lệ cần người duyệt)",
            lambda req, turn: ModelResponse(
                "tool_use",
                tool_name="add_comment",
                tool_args={"issue_id": "ISSUE-204", "body": "[TRIAGE] Lỗi tại booking_api.py:88"},
                tokens_used=75,
                cost_usd=0.0003,
            ),
        ),
        (
            "6. Limit (`repeated_call` chặn model gọi lặp tool)",
            lambda req, turn: ModelResponse("tool_use", tool_name="search_issues", tool_args={"query": "500 booking"}, tokens_used=45, cost_usd=0.0002),
        ),
    ]

    all_events: list[dict] = []
    lines = [
        "# Log chạy thử Harness H01",
        "",
        "Cấu hình sử dụng: `harness-config.json` (khớp với `.claude/settings.json` và `pre_tool_use_hook.py`).",
        "Các phản hồi model bên dưới là giả lập xác định (offline); xem phiên live Gemini tại `log-live.md` và phiên Codex CLI tại `log-codex-cli.md`.",
        "",
        "| Kịch bản | Trạng thái dừng | Số lượt | Token | Chi phí (USD) | Tool đã thực thi | Ghi chú |",
        "|---|---|---:|---:|---:|---|---|",
    ]

    for title, model_fn in scenarios:
        executed.clear()
        res = harness.run(title, model_fn)
        tools_str = ", ".join(executed) if executed else "*(không chạy)*"
        lines.append(
            f"| {title} | `{res.status}` | {res.turns} | {res.total_tokens} | {res.total_cost_usd:.4f} | {tools_str} | {res.final_text} |"
        )
        for ev in res.events:
            all_events.append({"scenario": title, **ev})

    tracer = Tracer()
    tracer.events = all_events
    tracer.write_jsonl(TRACE_PATH)
    LOG_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"OFFLINE DONE: {len(all_events)} sự kiện -> {TRACE_PATH.name}, {LOG_MD_PATH.name}")


if __name__ == "__main__":
    main()
