"""Kiểm thử offline cho bộ nhớ dài hạn qua tool (DoD M4 mục 13 · AG 08)."""
import tempfile
import unittest
from pathlib import Path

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

    def test_requires_source_and_valid_iso_date(self):
        with self.assertRaises(MemoryError):
            memory_upsert("acme", "viet", "k", "v", "", "2026-12-29", self.store)
        with self.assertRaises(MemoryError):
            memory_upsert("acme", "viet", "k", "v", "ci.log", "29-12-2026", self.store)

    def test_blocks_credentials_in_key_or_value(self):
        with self.assertRaises(MemoryError):
            memory_upsert("acme", "viet", "gemini_api_key", "abc123", "env", "2026-12-29", self.store)
        with self.assertRaises(MemoryError):
            memory_upsert("acme", "viet", "db_note", "password=supersecret", "chat", "2026-12-29", self.store)
        with self.assertRaises(MemoryError):
            memory_upsert("acme", "viet", "provider_key", "sk-1234567890abcdefghijklmn", "chat", "2026-12-29", self.store)
        self.assertEqual(memory_list("acme", "viet", self.store), [])

    def test_blocks_scope_path_traversal(self):
        with self.assertRaises(MemoryError):
            memory_upsert("../other", "viet", "k", "v", "src", "2026-12-29", self.store)
        with self.assertRaises(MemoryError):
            memory_get("acme", "../../etc", "k", self.store)

    def test_tool_interface_and_delete(self):
        names = {t["name"] for t in MEMORY_TOOL_SPECS}
        self.assertEqual(names, {"memory_upsert", "memory_get", "memory_list", "memory_delete"})
        res = execute_memory_tool(
            "memory_upsert",
            {
                "tenant_id": "acme",
                "user_id": "viet",
                "key": "build_cmd",
                "value": "python -B -m unittest",
                "source": "repo/README.md",
                "date": "2026-12-29",
            },
            store_dir=self.store,
        )
        self.assertTrue(res["ok"])
        self.assertTrue(memory_delete("acme", "viet", "build_cmd", self.store))
        self.assertFalse(memory_delete("acme", "viet", "build_cmd", self.store))


if __name__ == "__main__":
    unittest.main()
