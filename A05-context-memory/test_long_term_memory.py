"""Kiểm thử offline cho bộ nhớ dài hạn qua tool đã nối vào agent A05 (DoD M4 mục 13 · AG 08)."""
import json
import tempfile
import unittest
from pathlib import Path

import agent
from long_term_memory import (
    MEMORY_TOOL_SPECS,
    MemoryError,
    execute_memory_tool,
    memory_delete,
    memory_get,
    memory_list,
    memory_upsert,
)


class TestLongTermMemory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_schema_hides_scope_from_model(self):
        for spec in MEMORY_TOOL_SPECS:
            props = set(spec["parameters"]["properties"].keys())
            self.assertNotIn("tenant_id", props)
            self.assertNotIn("user_id", props)
            self.assertFalse(spec["parameters"].get("additionalProperties", True))

    def test_harness_rejects_model_spoofed_scope(self):
        res = execute_memory_tool(
            "memory_get",
            {"tenant_id": "other-tenant", "user_id": "admin", "key": "secret_note"},
            tenant_id="acme",
            user_id="viet",
            store_dir=self.store,
        )
        self.assertFalse(res["ok"])
        self.assertIn("tenant_id", res["error"])

    def test_upsert_updates_instead_of_appending(self):
        first = memory_upsert(
            "acme", "viet", "ci_timezone", "UTC+0", "ci-01.log", "2026-12-20", self.store
        )
        second = memory_upsert(
            "acme", "viet", "ci_timezone", "UTC+7", "ci-03.log", "2026-12-29", self.store
        )
        self.assertEqual(first["action"], "created")
        self.assertEqual(second["action"], "updated")
        self.assertEqual(second["entry"]["version"], 2)
        items = memory_list("acme", "viet", self.store)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["value"], "UTC+7")
        self.assertEqual(items[0]["source"], "ci-03.log")
        self.assertEqual(items[0]["date"], "2026-12-29")

    def test_isolated_by_tenant_and_user(self):
        memory_upsert("tenant-a", "user-1", "preferred_lang", "vi", "profile", "2026-12-29", self.store)
        memory_upsert("tenant-b", "user-1", "preferred_lang", "en", "profile", "2026-12-29", self.store)
        self.assertEqual(memory_get("tenant-a", "user-1", "preferred_lang", self.store)["value"], "vi")
        self.assertEqual(memory_get("tenant-b", "user-1", "preferred_lang", self.store)["value"], "en")
        self.assertIsNone(memory_get("tenant-a", "user-2", "preferred_lang", self.store))

    def test_invalid_date_returns_error_instead_of_raising(self):
        res = execute_memory_tool(
            "memory_upsert",
            {
                "key": "ci_date",
                "value": "ok",
                "source": "ci-01.log",
                "date": "2026-13-45",
            },
            tenant_id="acme",
            user_id="viet",
            store_dir=self.store,
        )
        self.assertFalse(res["ok"])
        self.assertIn("2026-13-45", res["error"])
        with self.assertRaises(MemoryError):
            memory_upsert("acme", "viet", "k", "v", "", "2026-12-29", self.store)

    def test_blocks_credentials_in_key_value_and_source(self):
        blocked_cases = [
            ("github_token", "abc123", "profile"),
            ("gemini_api_key", "abc123", "env"),
            ("note_1", "Mật khẩu là supersecret123", "chat"),
            ("note_2", "Bình thường", "sk-1234567890abcdefghijklmn"),
            ("note_3", "password=supersecret", "chat"),
            ("note_4", "sk-proj-12345678", "chat"),
        ]
        for key, value, source in blocked_cases:
            res = execute_memory_tool(
                "memory_upsert",
                {"key": key, "value": value, "source": source, "date": "2026-12-29"},
                tenant_id="acme",
                user_id="viet",
                store_dir=self.store,
            )
            self.assertFalse(res["ok"], f"Phải chặn case {(key, value, source)}")
        self.assertEqual(memory_list("acme", "viet", self.store), [])

    def test_blocks_scope_path_traversal(self):
        with self.assertRaises(MemoryError):
            memory_upsert("../other", "viet", "k", "v", "src", "2026-12-29", self.store)
        with self.assertRaises(MemoryError):
            memory_get("acme", "../../etc", "k", self.store)

    def test_wired_into_a05_agent_loop_with_harness_scope(self):
        captured_tools = []
        replies = iter([
            {
                "steps": [
                    {
                        "type": "function_call",
                        "id": "m1",
                        "name": "memory_upsert",
                        "arguments": {
                            "key": "ci_timezone",
                            "value": "UTC+7",
                            "source": "build-03.log",
                            "date": "2026-12-30",
                        },
                    }
                ],
                "usage": {"total_input_tokens": 100, "total_output_tokens": 20},
            },
            {
                "steps": [
                    {
                        "type": "function_call",
                        "id": "m2",
                        "name": "memory_get",
                        "arguments": {
                            "tenant_id": "other-tenant",
                            "user_id": "other-user",
                            "key": "ci_timezone",
                        },
                    }
                ],
                "usage": {"total_input_tokens": 120, "total_output_tokens": 20},
            },
            {
                "steps": [
                    {
                        "type": "function_call",
                        "id": "m3",
                        "name": "memory_list",
                        "arguments": {},
                    }
                ],
                "usage": {"total_input_tokens": 130, "total_output_tokens": 20},
            },
            {
                "steps": [{"type": "model_output", "content": [{"type": "text", "text": "Đã lưu xong."}]}],
                "usage": {"total_input_tokens": 140, "total_output_tokens": 10},
            },
        ])

        def fake_model(_sys, _steps, tools, _max_out):
            captured_tools.append([t["name"] for t in tools])
            return next(replies)

        notes_file = self.store / "NOTES.md"
        result = agent.run(
            "co-don",
            notes_path=notes_file,
            tenant_id="acme",
            user_id="viet",
            enable_long_term_memory=True,
            memory_store_dir=self.store,
            model_fn=fake_model,
        )
        self.assertEqual(result["final"], "Đã lưu xong.")
        self.assertIn("memory_upsert", captured_tools[0])
        # Harness tự gán (acme, viet) và chặn spoof scope ở lượt 2
        self.assertEqual(memory_get("acme", "viet", "ci_timezone", self.store)["value"], "UTC+7")
        self.assertIsNone(memory_get("other-tenant", "other-user", "ci_timezone", self.store))
        self.assertTrue(memory_delete("acme", "viet", "ci_timezone", self.store))
        self.assertFalse(memory_delete("acme", "viet", "ci_timezone", self.store))


if __name__ == "__main__":
    unittest.main()
