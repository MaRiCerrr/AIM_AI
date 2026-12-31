"""Unit test offline kiểm chứng 3 tầng nạp skill, giới hạn quyền và hàm lần vết lỗi (H02)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from skill_harness import SkillHarness, diagnose_trace


SKILLS_DIR = Path(__file__).parent / "skills"


class TestSkillHarness(unittest.TestCase):
    def test_full_three_levels_loading_and_script_execution(self) -> None:
        h = SkillHarness(SKILLS_DIR, allowed_tools={"read_file", "run_script"})
        res = h.run(
            "Thiết kế test case cho chức năng đặt phòng",
            lambda task, meta: "test-case-design",
            reference_path="references/checklist.md",
            script_path="scripts/validate_cases.py",
            script_input=[
                {"id": "TC-1", "group": "happy"},
                {"id": "TC-2", "group": "boundary"},
                {"id": "TC-3", "group": "negative"},
            ],
        )
        self.assertEqual(res.status, "ok")
        self.assertEqual(diagnose_trace(res.events, "test-case-design"), "ok")
        self.assertGreater(res.level1_chars, 0)
        self.assertGreater(res.level2_chars, res.level1_chars)
        self.assertGreater(res.level3_chars, 0)
        self.assertIn('"ok": true', res.output)

    def test_case_study_harness_without_shell_tool_blocks_skill(self) -> None:
        # Case study gốc H02: harness chỉ có read_file, thiếu run_script
        h = SkillHarness(SKILLS_DIR, allowed_tools={"read_file"})
        res = h.run(
            "Thiết kế test case",
            lambda task, meta: "test-case-design",
            script_path="scripts/validate_cases.py",
        )
        self.assertEqual(res.status, "missing_tool_or_permission")
        self.assertEqual(diagnose_trace(res.events, "test-case-design"), "missing_tool_or_permission")

    def test_diagnose_not_discovered_missing_frontmatter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "broken-skill"
            bad.mkdir()
            (bad / "SKILL.md").write_text("# Skill thiếu frontmatter\n", encoding="utf-8")
            h = SkillHarness(Path(tmp), allowed_tools={"read_file"})
            res = h.run("Chạy broken-skill", lambda task, meta: "broken-skill")
            self.assertEqual(res.status, "not_discovered")
            self.assertEqual(diagnose_trace(res.events, "broken-skill"), "not_discovered")

    def test_diagnose_not_selected_when_model_returns_none(self) -> None:
        h = SkillHarness(SKILLS_DIR, allowed_tools={"read_file", "run_script"})
        res = h.run("Câu hỏi mơ hồ", lambda task, meta: None)
        self.assertEqual(res.status, "not_selected")
        self.assertEqual(diagnose_trace(res.events, "test-case-design"), "not_selected")

    def test_diagnose_load_failed_on_missing_or_traversal_reference(self) -> None:
        h = SkillHarness(SKILLS_DIR, allowed_tools={"read_file", "run_script"})
        r_miss = h.run("Thiết kế test", lambda task, meta: "test-case-design", reference_path="references/khong-ton-tai.md")
        self.assertEqual(r_miss.status, "load_failed")
        self.assertEqual(diagnose_trace(r_miss.events, "test-case-design"), "load_failed")

        r_trav = h.run("Traversal", lambda task, meta: "test-case-design", reference_path="../../DE-BAI.md")
        self.assertEqual(r_trav.status, "load_failed")
        self.assertEqual(diagnose_trace(r_trav.events, "test-case-design"), "load_failed")

    def test_duplicate_skill_name_is_flagged_without_overwriting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for folder in ("skill-a", "skill-b"):
                d = Path(tmp) / folder
                d.mkdir()
                (d / "SKILL.md").write_text(f"---\nname: dup-skill\ndescription: Mô tả từ {folder}\n---\n# {folder}\n", encoding="utf-8")
            h = SkillHarness(Path(tmp), allowed_tools={"read_file"})
            res = h.run("Chạy dup", lambda t, m: "dup-skill")
            self.assertEqual(res.status, "ok")
            self.assertIn("skill-a", h.catalog["dup-skill"].skill_md.parent.name)
            self.assertTrue(any(e["event"] == "skill_discovered" and not e.get("ok") and "Trùng tên" in e.get("reason", "") for e in res.events))

    def test_diagnose_script_failed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "fail-skill"
            (d / "scripts").mkdir(parents=True)
            (d / "SKILL.md").write_text("---\nname: fail-skill\ndescription: Demo script lỗi\nrequired_tools: run_script\n---\n", encoding="utf-8")
            (d / "scripts" / "boom.py").write_text("import sys\nprint('Lỗi cú pháp dữ liệu', file=sys.stderr)\nsys.exit(1)\n", encoding="utf-8")
            h = SkillHarness(Path(tmp), allowed_tools={"run_script"})
            res = h.run("Chạy fail-skill", lambda t, m: "fail-skill", script_path="scripts/boom.py")
            self.assertEqual(res.status, "script_failed")
            self.assertEqual(diagnose_trace(res.events, "fail-skill"), "script_failed")


if __name__ == "__main__":
    unittest.main()
