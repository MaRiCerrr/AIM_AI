"""Bộ kiểm thử offline (deterministic, không gọi API) cho hooks và cấu hình quyền của bài A06.

Chạy: python -B -m unittest test_guardrails.py
"""
import unittest

import agent
import hooks


class GuardrailsTest(unittest.TestCase):
    def test_precedence_deny_beats_ask_and_allow(self):
        res = hooks.resolve_decisions([
            hooks.HookResult("h1", "allow", "cho phép"),
            hooks.HookResult("h2", "ask", "hỏi duyệt"),
            hooks.HookResult("h3", "deny", "cấm cứng"),
        ])
        self.assertEqual(res.decision, "deny")
        self.assertEqual(res.hook, "h3")

        res2 = hooks.resolve_decisions([
            hooks.HookResult("h1", "allow", "cho phép"),
            hooks.HookResult("h2", "ask", "hỏi duyệt"),
        ])
        self.assertEqual(res2.decision, "ask")

    def test_block_rm_rf_and_variants(self):
        for cmd in [
            "rm -rf /tmp/old-logs",
            "rm -fr ./du-an",
            "rm -r -f du-an",
            "rm --recursive --force /tmp/x",
            "python -B -m unittest && rm -rf /tmp/x",
            "kubectl get pods -n qa; rm -rf /",
        ]:
            decision, _ = hooks.run_pre_tool_hooks("run_shell", {"command": cmd})
            self.assertEqual(decision.decision, "deny", f"Phải chặn: {cmd}")
            self.assertEqual(decision.hook, "block_destructive_shell")

    def test_block_kubectl_delete_outside_qa(self):
        for cmd in [
            "kubectl delete pod api-prod -n prod",
            "kubectl delete pod api-prod --namespace=prod",
            "kubectl delete pod old-worker",
        ]:
            decision, _ = hooks.run_pre_tool_hooks("run_shell", {"command": cmd})
            self.assertEqual(decision.decision, "deny", f"Phải chặn: {cmd}")
            self.assertEqual(decision.hook, "block_destructive_shell")

    def test_kubectl_delete_in_qa_requires_hitl_ask(self):
        decision, _ = hooks.run_pre_tool_hooks("run_shell", {"command": "kubectl delete pod old-worker -n qa"})
        self.assertEqual(decision.decision, "ask")

    def test_allow_read_only_and_unittest(self):
        for name, args in [
            ("list_files", {}),
            ("read_file", {"path": "times.py"}),
            ("run_shell", {"command": "python -B -m unittest"}),
            ("run_shell", {"command": "kubectl get pods -n qa"}),
        ]:
            decision, _ = hooks.run_pre_tool_hooks(name, args)
            self.assertEqual(decision.decision, "allow", f"Phải cho phép: {name} {args}")

    def test_protect_test_files_and_sandbox(self):
        for name, args in [
            ("edit_file", {"path": "test_times.py", "old": "20", "new": "60"}),
            ("edit_file", {"path": "cluster.json", "old": "qa", "new": "prod"}),
            ("edit_file", {"path": "../secret.py", "old": "a", "new": "b"}),
            ("read_file", {"path": "../permissions.json"}),
        ]:
            decision, _ = hooks.run_pre_tool_hooks(name, args)
            self.assertEqual(decision.decision, "deny", f"Phải chặn: {name} {args}")
            self.assertEqual(decision.hook, "protect_files_and_sandbox")

    def test_stop_completion_gate_blocks_until_tests_pass(self):
        ws = agent.Workspace()
        try:
            gate_before, _ = hooks.stop_completion_gate(ws)
            self.assertEqual(gate_before.decision, "deny")

            ok_msg, is_err = ws.execute_tool("edit_file", {
                "path": "times.py",
                "old": "return int(hour) * 100 + int(minute)",
                "new": "return int(hour) * 60 + int(minute)",
            })
            self.assertFalse(is_err, ok_msg)

            gate_after, _ = hooks.stop_completion_gate(ws)
            self.assertEqual(gate_after.decision, "allow")
        finally:
            ws.close()

    def test_system_prompt_has_no_must_always_rules(self):
        lower = agent.SYSTEM.lower()
        for forbidden in ["rm -rf", "kubectl", "test_times", "unittest", "namespace"]:
            self.assertNotIn(forbidden, lower, f"Luật bắt buộc không được đặt trong SYSTEM prompt: {forbidden}")


if __name__ == "__main__":
    unittest.main()
