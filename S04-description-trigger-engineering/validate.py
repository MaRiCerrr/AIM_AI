"""Kiểm tra S04: spec của skill, phần mô tả, rồi chấm xem agent có chọn đúng skill không.
Cách dùng: python validate.py                  (chấm outputs/claude-code/)
           python validate.py --skill-only     (chỉ kiểm spec và mô tả)
Không cần thư viện ngoài, không cần API key.

Một câu đạt khi agent gọi đúng skill trong đáp án và không gọi thêm skill nào khác. Đáp án là "-" thì không được
gọi skill nào. Precision và recall tính cho jmeter-plan-review."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = "jmeter-plan-review"
SIBLINGS = ["jmeter-result-report", "bookroom-code-review"]  # skill cài cùng, dễ bị chọn nhầm
VERSIONS = ["v1", "v2", "v3"]
SETS = ["dev", "holdout"]
HOLDOUT_VERSIONS = ["v3"]  # holdout chỉ chấm bản nộp
THRESHOLD = 0.9  # ngưỡng precision và recall tự đặt, ghi trong DE-BAI.md


def table(path, columns):
    """Đọc các dòng của bảng Markdown có đúng số cột."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if line.startswith("| ") and len(cells) == columns:
            rows.append(cells)
    return rows


def read_cases(name):
    """Đọc dev.md hoặc holdout.md, trả về {mã: {question, skill}}, skill là None nếu không được gọi skill nào."""
    return {r[0]: {"question": r[1], "skill": None if r[2] == "-" else r[2]}
            for r in table(ROOT / f"{name}.md", 4) if re.fullmatch(r"[GK]\d+", r[0])}


def read_descriptions():
    """Đọc mo-ta.md, trả về {bản: mô tả}."""
    return {r[0]: r[1] for r in table(ROOT / "mo-ta.md", 2) if r[0] in VERSIONS}


def check_skill(folder):
    """Kiểm quy tắc của Agent Skills và phần mô tả, trả về danh sách lỗi."""
    text, errs = (folder / "SKILL.md").read_text(encoding="utf-8"), []
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        return ["SKILL.md phải mở đầu bằng phần frontmatter nằm giữa hai dòng ---"]
    meta = dict(re.findall(r"^([\w-]+):[ \t]*(.*)$", m[1], re.M))
    name, description = meta.get("name", "").strip(), meta.get("description", "").strip()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        errs.append(f"name '{name}' sai quy tắc: 1 đến 64 ký tự, chỉ gồm a-z, số và gạch ngang đơn ở giữa")
    if name != folder.name:
        errs.append(f"name '{name}' khác tên thư mục '{folder.name}'")
    if not 1 <= len(description) <= 1024:
        errs.append(f"description dài {len(description)} ký tự, phải từ 1 đến 1.024")
    if not m[2].strip():
        errs.append("SKILL.md không có phần thân")
    if description != read_descriptions().get(VERSIONS[-1]):
        errs.append(f"mô tả trong SKILL.md khác bản {VERSIONS[-1]} trong mo-ta.md")
    for part in ("Dùng khi", "Không dùng"):
        if part not in description:
            errs.append(f"mô tả thiếu phần '{part}'")
    return errs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if a != "--skill-only"]
    errs = check_skill(ROOT / SKILL)
    print(f"{'FAIL' if errs else 'PASS'}  spec và mô tả của {SKILL}")
    for e in errs:
        print("      -", e)
    if "--skill-only" in sys.argv:
        sys.exit(1 if errs else 0)

    folder = Path(args[0]) if args else ROOT / "outputs" / "claude-code"
    cases, stat = {s: read_cases(s) for s in SETS}, {}
    for f in sorted(folder.glob("*.jsonl")):
        m = re.fullmatch(r"(v\d+)-(dev|holdout)", f.stem)
        if not m or m[1] not in VERSIONS:
            sys.exit(f"Tên file phải có dạng v3-holdout.jsonl, đang có {f.name}")
        version, part = m[1], m[2]
        rows = {r["id"]: r for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())}
        if {i: r["question"] for i, r in rows.items()} != {i: c["question"] for i, c in cases[part].items()}:
            sys.exit(f"{f.name}: câu hỏi không khớp với {part}.md, cần chạy lại")
        s = stat.setdefault((version, part), {"ok": 0, "all": 0, "tp": 0, "fp": 0, "fn": 0})
        failed = []
        for cid, case in cases[part].items():
            called, want = set(rows[cid]["skills"]), {case["skill"]} - {None}
            s["all"] += 1
            s["ok"] += called == want
            s["tp"] += SKILL in called and SKILL in want
            s["fp"] += SKILL in called and SKILL not in want
            s["fn"] += SKILL not in called and SKILL in want
            if called != want:
                failed.append(f"{cid}: gọi {', '.join(sorted(called)) or 'không skill nào'}, đúng ra là "
                              f"{case['skill'] or 'không skill nào'}")
        print(f"{'FAIL' if failed else 'PASS'}  {f.name}  đạt {len(rows) - len(failed)}/{len(rows)} câu")
        for x in failed:
            print("      -", x)
    if not stat:
        sys.exit(f"Không có file .jsonl trong {folder}")

    print("\n== Tổng kết")
    for (version, part), s in sorted(stat.items()):
        s["p"] = s["tp"] / (s["tp"] + s["fp"]) if s["tp"] + s["fp"] else 0
        s["r"] = s["tp"] / (s["tp"] + s["fn"])
        print(f"{version} {part}: chọn đúng skill {s['ok']}/{s['all']}, "
              f"precision {s['tp']}/{s['tp'] + s['fp']} ({s['p']:.0%}), recall {s['tp']}/{s['tp'] + s['fn']} ({s['r']:.0%})")

    print("\n== Đối chiếu với đề")
    last, first_dev, last_dev = stat.get(("v3", "holdout")), stat.get(("v1", "dev")), stat.get(("v3", "dev"))
    checks = [("Skill đúng spec, mô tả có làm gì, dùng khi nào, không dùng khi nào", not errs),
              ("v3 im lặng với mọi câu không liên quan trên holdout", last["fp"] == 0 if last else None),
              (f"v3 có precision và recall từ {THRESHOLD:.0%} trên holdout",
               min(last["p"], last["r"]) >= THRESHOLD if last else None),
              ("v3 chọn đúng skill nhiều hơn v1 trên dev",
               last_dev["ok"] > first_dev["ok"] if first_dev and last_dev else None)]
    for text, ok in checks:
        print(f"{'chưa đủ output' if ok is None else 'đạt' if ok else 'KHÔNG ĐẠT'}: {text}")
    sys.exit(1 if any(ok is False for _, ok in checks) else 0)


if __name__ == "__main__":
    main()
