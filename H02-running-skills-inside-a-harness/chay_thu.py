"""Chạy 5 kịch bản offline minh họa vòng đời skill 3 tầng và cách lần vết lỗi trong log (H02)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from skill_harness import SkillHarness, diagnose_trace, write_jsonl


HERE = Path(__file__).parent
SKILLS_DIR = HERE / "skills"
TRACE_PATH = HERE / "trace-skills.jsonl"
LOG_MD_PATH = HERE / "log-chay-thu.md"


def main() -> None:
    all_events: list[dict] = []
    rows: list[str] = []

    def record(name: str, expected_skill: str, res) -> None:
        diag = diagnose_trace(res.events, expected_skill)
        rows.append(
            f"| {name} | `{res.status}` | `{diag}` | {res.level1_chars} / {res.level2_chars} / {res.level3_chars} | {res.output} |"
        )
        for ev in res.events:
            all_events.append({"scenario": name, **ev})

    # 1. Happy path đầy đủ 3 tầng (read_file + run_script)
    h_full = SkillHarness(SKILLS_DIR, allowed_tools={"read_file", "run_script"})
    record(
        "1. Đủ 3 tầng (`test-case-design`)",
        "test-case-design",
        h_full.run(
            "Thiết kế test case cho chức năng đặt phòng",
            lambda t, m: "test-case-design",
            reference_path="references/checklist.md",
            script_path="scripts/validate_cases.py",
            script_input=[
                {"id": "TC-1", "group": "happy"},
                {"id": "TC-2", "group": "boundary"},
                {"id": "TC-3", "group": "negative"},
            ],
        ),
    )

    # 2. Case study gốc: harness thiếu tool run_script
    h_readonly = SkillHarness(SKILLS_DIR, allowed_tools={"read_file"})
    record(
        "2. Harness thiếu `run_script` (case study)",
        "test-case-design",
        h_readonly.run(
            "Thiết kế test case",
            lambda t, m: "test-case-design",
            script_path="scripts/validate_cases.py",
        ),
    )

    # 3. Skill không được tìm thấy (thiếu frontmatter)
    with tempfile.TemporaryDirectory() as tmp:
        broken = Path(tmp) / "broken-skill"
        broken.mkdir()
        (broken / "SKILL.md").write_text("# Thiếu frontmatter\n", encoding="utf-8")
        h_broken = SkillHarness(Path(tmp), allowed_tools={"read_file"})
        record(
            "3. Không tìm thấy (thiếu frontmatter)",
            "broken-skill",
            h_broken.run("Chạy broken-skill", lambda t, m: "broken-skill"),
        )

    # 4. Task mơ hồ → model không chọn skill
    record(
        "4. Không được chọn (task mơ hồ)",
        "test-case-design",
        h_full.run("Giúp mình chút việc này nhé", lambda t, m: None),
    )

    # 5. Tìm thấy & chọn nhưng lỗi nạp Level 3 reference
    record(
        "5. Lỗi nạp Level 3 (thiếu file phụ)",
        "test-case-design",
        h_full.run(
            "Thiết kế test case",
            lambda t, m: "test-case-design",
            reference_path="references/missing.md",
        ),
    )

    # 6. Script phụ trả lỗi (`script_failed`)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "fail-script"
        (d / "scripts").mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: fail-script\ndescription: Script lỗi để test lần vết\nrequired_tools: run_script\n---\n", encoding="utf-8")
        (d / "scripts" / "check.py").write_text("import sys\nprint('Thiếu trường dữ liệu', file=sys.stderr)\nsys.exit(1)\n", encoding="utf-8")
        h_fail = SkillHarness(Path(tmp), allowed_tools={"run_script"})
        record(
            "6. Lỗi thực thi script (`script_failed`)",
            "fail-script",
            h_fail.run("Chạy script lỗi", lambda t, m: "fail-script", script_path="scripts/check.py"),
        )

    # 7. Trùng tên skill (`name` collision)
    with tempfile.TemporaryDirectory() as tmp:
        for folder in ("dup-1", "dup-2"):
            d = Path(tmp) / folder
            d.mkdir()
            (d / "SKILL.md").write_text(f"---\nname: dup-skill\ndescription: Bản từ {folder}\n---\n", encoding="utf-8")
        h_dup = SkillHarness(Path(tmp), allowed_tools={"read_file"})
        record(
            "7. Trùng tên skill (giữ bản đầu, ghi cảnh báo)",
            "dup-skill",
            h_dup.run("Chạy dup-skill", lambda t, m: "dup-skill"),
        )

    write_jsonl(all_events, TRACE_PATH)
    md = [
        "# Log chạy thử vòng đời Skill 3 tầng (H02)",
        "",
        "Các kịch bản dùng `SkillHarness` trong `skill_harness.py`; trace đầy đủ nằm tại `trace-skills.jsonl`.",
        "",
        "| Kịch bản | Trạng thái | Kết quả lần log (`diagnose_trace`) | Ký tự L1 / L2 / L3 | Ghi chú |",
        "|---|---|---|---|---|",
        *rows,
    ]
    LOG_MD_PATH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"OFFLINE DONE: {len(all_events)} sự kiện -> {TRACE_PATH.name}, {LOG_MD_PATH.name}")


if __name__ == "__main__":
    main()
