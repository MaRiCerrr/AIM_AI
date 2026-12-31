"""Kiểm thử offline toàn diện cho M01 (không gọi Gemini API)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from api_service import booking_api
from collision_guard import (
    GuardError,
    detect_file_collisions,
    enforce_disjoint_ownership,
    enforce_fanout_cap,
    verify_worktree_changes,
)
from graders import grade_docs, grade_review, strip_code_fence
from orchestrator import run_parallel_multiplexing, run_single_agent_baseline
from session_specs import SESSIONS


FAKE_TEST_CODE = '''import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api_service import booking_api


class TestBookingAPI(unittest.TestCase):
    def setUp(self):
        booking_api.reset_store()

    def test_create_ok(self):
        code, body = booking_api.create_booking("P101", "An", 9, 10, "Họp tuần", 4)
        self.assertEqual(code, 201)
        self.assertEqual(body["id"], "BK-001")

    def test_invalid_room(self):
        code, _ = booking_api.create_booking("P999", "An", 9, 10, "Họp")
        self.assertEqual(code, 400)

    def test_invalid_hour_type(self):
        code, _ = booking_api.create_booking("P101", "An", "9", 10, "Họp")
        self.assertEqual(code, 400)

    def test_conflict(self):
        booking_api.create_booking("P101", "An", 9, 11, "A")
        code, _ = booking_api.create_booking("P101", "Bình", 10, 12, "B")
        self.assertEqual(code, 409)

    def test_get_and_cancel(self):
        _, created = booking_api.create_booking("P102", "Chi", 13, 14, "Demo")
        code, _ = booking_api.get_booking(created["id"])
        self.assertEqual(code, 200)
        code, cancelled = booking_api.cancel_booking(created["id"], "Đổi lịch")
        self.assertEqual(code, 200)
        self.assertEqual(cancelled["status"], "cancelled")

    def test_list_and_availability(self):
        booking_api.create_booking("P201", "Dung", 8, 9, "Standup")
        code, data = booking_api.list_bookings(room_id="P201")
        self.assertEqual(code, 200)
        self.assertEqual(data["total"], 1)
        code, avail = booking_api.check_availability("P201", 8, 9)
        self.assertEqual(code, 200)
        self.assertFalse(avail["available"])
'''

FAKE_DOCS_MD = """# Tài liệu API Booking
Danh sách phòng hợp lệ `VALID_ROOMS`: P101, P102, P201, P202.
- `create_booking`: trả 201, 400, 409.
- `get_booking`: trả 200, 404.
- `list_bookings`: trả 200.
- `cancel_booking`: trả 200, 404.
- `check_availability`: trả 200, 400.
```python
booking_api.create_booking("P101", "An", 9, 10, "Sync")
```
"""

FAKE_REVIEW_MD = """# Review booking_api.py
| Lỗi | Mức độ | Hàm |
|---|---|---|
| Chồng lấn biên `<=` và `>=` làm lịch nối tiếp 9-10 và 10-11 bị lỗi | Cao | `_has_conflict` |
| Thiếu validate `title` rỗng và `attendees` âm | Trung bình | `create_booking` |
| `cancel_booking` cho phép hủy lại booking đã hủy thay vì 409 | Trung bình | `cancel_booking` |
| `get_booking` trả về trực tiếp dict gốc có thể bị mutate | Cao | `get_booking` |
| `check_availability` không kiểm tra `VALID_ROOMS` | Thấp | `check_availability` |
"""


def fake_model(system, steps, tools=None, output_tokens=2048, timeout=90):
    last_step = steps[-1]
    last_prompt = last_step["content"][0]["text"]
    if "unit test" in last_prompt:
        text = f"```python\n{FAKE_TEST_CODE}\n```"
    elif "API_DOCS.md" in last_prompt:
        text = FAKE_DOCS_MD
    else:
        text = FAKE_REVIEW_MD
    in_tok = 100 * len(steps)
    out_tok = 80
    return {
        "text": text,
        "usage": {"input_tokens": in_tok, "output_tokens": out_tok, "total_tokens": in_tok + out_tok},
        "latency_s": 0.05,
    }


class TestCollisionGuard(unittest.TestCase):
    def test_fanout_cap_valid(self):
        self.assertTrue(enforce_fanout_cap(SESSIONS, 2, 4))

    def test_fanout_cap_rejects_one_or_five(self):
        with self.assertRaises(GuardError):
            enforce_fanout_cap(SESSIONS[:1], 2, 4)
        extra = [dict(SESSIONS[0], id=f"s{i}", branch=f"b{i}", allowed_files=[f"f{i}.md"]) for i in range(5)]
        with self.assertRaises(GuardError):
            enforce_fanout_cap(extra, 2, 4)

    def test_fanout_rejects_duplicate_branch(self):
        bad = [
            {"id": "a", "branch": "same", "allowed_files": ["a.md"]},
            {"id": "b", "branch": "same", "allowed_files": ["b.md"]},
        ]
        with self.assertRaises(GuardError):
            enforce_fanout_cap(bad)

    def test_disjoint_ownership_detects_overlap(self):
        bad = [
            {"id": "a", "branch": "b1", "allowed_files": ["outputs/shared.md"]},
            {"id": "b", "branch": "b2", "allowed_files": ["outputs/shared.md"]},
        ]
        with self.assertRaises(GuardError):
            enforce_disjoint_ownership(bad)

    def test_verify_worktree_changes_blocks_outside_file(self):
        with self.assertRaises(GuardError):
            verify_worktree_changes(["outputs/a.md", "api_service/booking_api.py"], ["outputs/a.md"], "docs")

    def test_detect_file_collisions(self):
        self.assertEqual(detect_file_collisions({"a": ["x.py"], "b": ["y.md"]}), {})
        self.assertEqual(
            detect_file_collisions({"a": ["x.py", "shared.md"], "b": ["shared.md"]}),
            {"shared.md": ["a", "b"]},
        )


class TestGraders(unittest.TestCase):
    def test_strip_code_fence(self):
        self.assertEqual(strip_code_fence("```python\nprint(1)\n```"), "print(1)")
        self.assertEqual(strip_code_fence("```markdown\n# Tiêu đề\n```"), "# Tiêu đề")

    def test_grade_docs_and_review(self):
        docs_res = grade_docs(FAKE_DOCS_MD)
        self.assertTrue(docs_res["passed"])
        rev_res = grade_review(FAKE_REVIEW_MD)
        self.assertTrue(rev_res["passed"])
        self.assertEqual(rev_res["issues_found"], 5)

    def test_grade_review_no_boundary_false_positive(self):
        sample = (
            "1. `create_booking`: trường `attendees <= 0` và `start_hour >= end_hour` chưa được kiểm tra (Trung bình).\n"
            "2. `cancel_booking`: hủy lại booking đã hủy (Trung bình).\n"
            "3. `get_booking`: trả về trực tiếp dict gốc (Cao).\n"
        )
        res = grade_review(sample)
        self.assertFalse(res["matched"]["boundary_overlap"])
        self.assertEqual(res["issues_found"], 3)

    def test_grade_tests_blocks_untrusted_code_before_exec(self):
        from tempfile import TemporaryDirectory
        from graders import grade_tests, inspect_untrusted_test_source

        malicious = (
            "import os\n"
            "import unittest\n"
            "from api_service import booking_api\n"
            "os.system('echo PWNED')\n"
            "class T(unittest.TestCase):\n"
            "    def test_x(self): self.assertTrue(True)\n"
        )
        safe, violations = inspect_untrusted_test_source(malicious)
        self.assertFalse(safe)
        self.assertTrue(any("os" in v for v in violations))
        self.assertTrue(any("system" in v for v in violations))

        with TemporaryDirectory() as tmp:
            bad_file = Path(tmp) / "test_evil.py"
            bad_file.write_text(malicious, encoding="utf-8")
            res = grade_tests(bad_file, cwd=ROOT)
            self.assertFalse(res["passed"])
            self.assertTrue(res["blocked_untrusted_code"])
            self.assertEqual(res["tests_run"], 0)


class TestOrchestratorOffline(unittest.TestCase):
    def setUp(self):
        booking_api.reset_store()
        self.source_code = (ROOT / "api_service" / "booking_api.py").read_text(encoding="utf-8")

    def test_parallel_worktrees_and_merge(self):
        res = run_parallel_multiplexing(self.source_code, fake_model)
        self.assertEqual(res["session_count"], 3)
        self.assertEqual(res["collisions"], {})
        self.assertEqual(len(res["merges"]), 3)
        self.assertTrue(all(not m["conflict"] for m in res["merges"]))
        self.assertTrue(res["grades"]["tests"]["passed"])
        self.assertTrue(res["grades"]["docs"]["passed"])
        self.assertTrue(res["grades"]["api_review"]["passed"])
        # Each parallel session has its own fresh context (1 message)
        self.assertTrue(all(s["isolated_context"] and s["messages_in_context"] == 1 for s in res["sessions"]))

    def test_baseline_runs_in_shared_context(self):
        res = run_single_agent_baseline(self.source_code, fake_model)
        self.assertEqual(res["session_count"], 1)
        self.assertTrue(res["grades"]["tests"]["passed"])
        self.assertEqual([t["messages_in_context"] for t in res["tasks"]], [1, 3, 5])


if __name__ == "__main__":
    unittest.main()
