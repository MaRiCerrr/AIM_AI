"""Unit test offline kiểm chứng đầy đủ 8 thành phần, quyền, hook, timeout và checkpoint của harness H01."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from harness import AgentHarness, ContextManager, ModelResponse, SkillLoader, ToolRegistry


HERE = Path(__file__).parent
CONFIG_PATH = HERE / "harness-config.json"
HOOK_SCRIPT = HERE / "pre_tool_use_hook.py"


def make_registry(called: list[str]) -> ToolRegistry:
    reg = ToolRegistry()
    reg.register("read_log", lambda path: (called.append(f"read_log:{path}"), f"LOG({path}): NullPointer at booking.py:42")[1])
    reg.register("search_issues", lambda query: (called.append(f"search_issues:{query}"), "ISSUE-101: Lỗi null booking")[1])
    reg.register("add_comment", lambda issue_id, body: (called.append(f"add_comment:{issue_id}"), f"OK:{issue_id}")[1])
    reg.register("delete_issue", lambda issue_id: (called.append(f"delete_issue:{issue_id}"), "DELETED")[1])
    reg.register("Bash", lambda command: (called.append(f"Bash:{command}"), "OK")[1])
    return reg


class TestAgentHarness(unittest.TestCase):
    def test_happy_path_model_proposes_harness_executes(self) -> None:
        called: list[str] = []
        harness = AgentHarness.from_config_file(CONFIG_PATH, make_registry(called))

        def model_fn(req: dict, turn: int) -> ModelResponse:
            if turn == 1:
                return ModelResponse(stop_reason="tool_use", tool_name="read_log", tool_args={"path": "ci.log"}, tokens_used=120, cost_usd=0.001)
            return ModelResponse(stop_reason="end_turn", text="Nguyên nhân: NullPointer ở booking.py:42", tokens_used=80, cost_usd=0.001)

        with tempfile.TemporaryDirectory() as tmp:
            ckpt = Path(tmp) / "state.json"
            res = harness.run("Kiểm tra lỗi CI", model_fn, checkpoint_path=ckpt)
            self.assertEqual(res.status, "end_turn")
            self.assertEqual(called, ["read_log:ci.log"])
            self.assertEqual(res.state["completed_tools"], ["read_log"])
            saved = json.loads(ckpt.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"], "end_turn")
            self.assertEqual(saved["completed_tools"], ["read_log"])

    def test_deny_blocks_tool_and_wildcard_pattern(self) -> None:
        called: list[str] = []
        harness = AgentHarness.from_config_file(CONFIG_PATH, make_registry(called))

        r1 = harness.run("Xóa issue cũ", lambda req, turn: ModelResponse("tool_use", tool_name="delete_issue", tool_args={"issue_id": "101"}))
        self.assertEqual(r1.status, "denied")
        r2 = harness.run("Xóa thư mục", lambda req, turn: ModelResponse("tool_use", tool_name="Bash", tool_args={"command": "rm -rf /tmp/x"}))
        self.assertEqual(r2.status, "denied")
        self.assertEqual(called, [])

    def test_hook_blocks_secret_path_and_traversal_without_false_positive(self) -> None:
        called: list[str] = []
        harness = AgentHarness.from_config_file(CONFIG_PATH, make_registry(called))

        r_env = harness.run("Đọc .env", lambda req, turn: ModelResponse("tool_use", tool_name="read_log", tool_args={"path": ".env.local"}))
        self.assertEqual(r_env.status, "denied")

        r_trav = harness.run("Traversal", lambda req, turn: ModelResponse("tool_use", tool_name="read_log", tool_args={"path": "../../etc/passwd"}))
        self.assertEqual(r_trav.status, "denied")
        self.assertIn("thoát khỏi workspace", r_trav.final_text)

        # Không báo nhầm (false positive) khi query bình thường nhắc tới từ "secrets"
        def ok_model(req: dict, turn: int) -> ModelResponse:
            if turn == 1:
                return ModelResponse("tool_use", tool_name="search_issues", tool_args={"query": "how to rotate secrets doc"})
            return ModelResponse("end_turn", text="Đã tìm thấy tài liệu.")

        r_ok = harness.run("Tìm tài liệu secrets", ok_model)
        self.assertEqual(r_ok.status, "end_turn")
        self.assertEqual(called, ["search_issues:how to rotate secrets doc"])

    def test_ask_pauses_and_enforces_comment_prefix_before_ask(self) -> None:
        called: list[str] = []
        harness = AgentHarness.from_config_file(CONFIG_PATH, make_registry(called))

        bad = harness.run(
            "Comment sai format",
            lambda req, turn: ModelResponse("tool_use", tool_name="add_comment", tool_args={"issue_id": "ISSUE-101", "body": "thiếu prefix"}),
        )
        self.assertEqual(bad.status, "denied")
        self.assertIn("[TRIAGE]", bad.final_text)

        def good_model(req: dict, turn: int) -> ModelResponse:
            if turn == 1:
                return ModelResponse("tool_use", tool_name="add_comment", tool_args={"issue_id": "ISSUE-101", "body": "[TRIAGE] Đã tìm ra nguyên nhân"})
            return ModelResponse("end_turn", text="Đã comment.")

        first = harness.run("Ghi comment đúng format", good_model)
        self.assertEqual(first.status, "approval_required")
        self.assertEqual(called, [])
        assert first.pending_approval is not None

        second = harness.run("Ghi comment đúng format", good_model, approved_calls={first.pending_approval["signature"]})
        self.assertEqual(second.status, "end_turn")
        self.assertEqual(called, ["add_comment:ISSUE-101"])

    def test_disable_bypass_permissions_mode(self) -> None:
        called: list[str] = []
        harness = AgentHarness.from_config_file(CONFIG_PATH, make_registry(called))
        res = harness.run("Thử bypass", lambda r, t: ModelResponse("tool_use", tool_name="read_log", tool_args={"path": "ci.log"}), bypass_requested=True)
        self.assertEqual(res.status, "denied")
        self.assertEqual(called, [])

    def test_repeated_call_and_max_turns_limits(self) -> None:
        called: list[str] = []
        harness = AgentHarness.from_config_file(CONFIG_PATH, make_registry(called))
        r_rep = harness.run("Lặp", lambda r, t: ModelResponse("tool_use", tool_name="read_log", tool_args={"path": "ci.log"}))
        self.assertEqual(r_rep.status, "repeated_call")
        self.assertEqual(len(called), 2)

        r_turn = harness.run("Nhiều lượt", lambda r, t: ModelResponse("tool_use", tool_name="read_log", tool_args={"path": f"ci-{t}.log"}))
        self.assertEqual(r_turn.status, "max_turns")
        self.assertEqual(r_turn.turns, 5)

    def test_tool_timeout_and_budgets(self) -> None:
        reg = make_registry([])
        reg.register("read_log", lambda path: (time.sleep(0.25), "slow")[1])
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        cfg["limits"]["tool_timeout_s"] = 0.05
        h_to = AgentHarness(cfg, reg)
        r_to = h_to.run("Tool treo", lambda r, t: ModelResponse("tool_use", tool_name="read_log", tool_args={"path": "hang.log"}))
        self.assertEqual(r_to.status, "tool_timeout")

        cfg["limits"]["tool_timeout_s"] = 2.0
        cfg["limits"]["max_tokens"] = 100
        h_tok = AgentHarness(cfg, make_registry([]))
        self.assertEqual(h_tok.run("Quá token", lambda r, t: ModelResponse("end_turn", text="x", tokens_used=150)).status, "max_tokens_budget")

        cfg["limits"]["max_tokens"] = 4000
        cfg["limits"]["max_cost_usd"] = 0.01
        h_cost = AgentHarness(cfg, make_registry([]))
        self.assertEqual(h_cost.run("Quá tiền", lambda r, t: ModelResponse("end_turn", text="x", cost_usd=0.02)).status, "max_cost_usd")

    def test_context_manager_keeps_initial_task_when_trimming(self) -> None:
        cm = ContextManager(max_context_tokens=40)
        msgs = [
            {"role": "user", "content": "TASK_GOC: tìm nguyên nhân lỗi CI"},
            {"role": "tool", "name": "read_log", "content": "A" * 200},
            {"role": "tool", "name": "search_issues", "content": "B" * 200},
            {"role": "tool", "name": "read_log", "content": "C" * 30},
        ]
        built = cm.build("sys", msgs, [])
        self.assertTrue(built["trimmed"])
        self.assertGreaterEqual(built["compacted_count"], 1)
        self.assertEqual(built["messages"][0]["content"], "TASK_GOC: tìm nguyên nhân lỗi CI")
        self.assertIn("[COMPACTED", built["messages"][1]["content"])
        self.assertEqual(built["messages"][-1]["content"], "C" * 30)

    def test_skill_loader_three_levels_and_traversal_guard(self) -> None:
        loader = SkillLoader(HERE / "skills")
        catalog = loader.discover()
        self.assertGreaterEqual(len(catalog), 1)
        self.assertEqual(catalog[0]["name"], "ci-triage")
        self.assertIn("read_log", catalog[0]["description"])

        body = loader.load_body("ci-triage")
        self.assertIn("CI Triage", body)

        ref = loader.load_reference("ci-triage", "references/error-codes.md")
        self.assertIn("KeyError", ref)

        with self.assertRaises(ValueError):
            loader.load_reference("ci-triage", "../../harness-config.json")

    def test_model_refusal_and_max_tokens_stop_reasons(self) -> None:
        harness = AgentHarness.from_config_file(CONFIG_PATH, make_registry([]))
        self.assertEqual(harness.run("x", lambda r, t: ModelResponse("refusal", text="Từ chối")).status, "refusal")
        self.assertEqual(harness.run("x", lambda r, t: ModelResponse("max_tokens", text="Bị cắt")).status, "max_tokens")

    def test_pre_tool_use_hook_subprocess_and_settings_json(self) -> None:
        settings_path = HERE / ".claude" / "settings.json"
        data = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertIn("hooks", data)
        self.assertIn("PreToolUse", data["hooks"])
        self.assertEqual(data["permissions"]["disableBypassPermissionsMode"], "disable")

        blocked = subprocess.run(
            [sys.executable, "-B", str(HOOK_SCRIPT)],
            input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": ".env.production"}}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("Hook PreToolUse", blocked.stderr)

        allowed = subprocess.run(
            [sys.executable, "-B", str(HOOK_SCRIPT)],
            input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": "logs/ci.log"}}),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(allowed.returncode, 0)


if __name__ == "__main__":
    unittest.main()
