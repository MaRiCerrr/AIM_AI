"""Kiểm tra S01: thư mục skill đúng spec, rồi chấm output của run.py theo đáp án và so sánh các bản skill.
Cách dùng: python validate.py                       (chấm outputs/claude-code/)
           python validate.py --spec-only           (chỉ kiểm spec của skill)
Không cần thư viện ngoài, không cần API key.

Mỗi câu PASS khi agent gọi hoặc không gọi skill đúng như đáp án. Câu có review thì còn phải đọc đúng
tài liệu, tìm đủ lỗi, kết luận đúng và viết đúng mẫu báo cáo. Câu không nói rõ file nào thì phải hỏi lại."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = "bookroom-code-review"
VERSIONS = ["v1", "v2", "v3"]
SETS = ["dev", "holdout", "holdout-moi"]  # holdout-moi chỉ chạy bản cuối
RUNS = 3
HEADING = "## Kết quả review"
CLEAN = "Không tìm thấy lỗi."
CRITERIA = ["gọi skill", "tài liệu", "đủ lỗi", "kết luận", "mẫu báo cáo", "cần xác nhận"]


def version_files(version):
    """Đường dẫn SKILL.md và mẫu báo cáo của một bản. Bản cuối nằm trong thư mục skill."""
    if version == VERSIONS[-1]:
        return ROOT / SKILL / "SKILL.md", ROOT / SKILL / "assets" / "mau-bao-cao.md"
    old = ROOT / "skill-versions"
    return old / f"SKILL-{version}.md", old / "mau-bao-cao-v1-v2.md"


# ---- Kiểm spec ----

def check_spec(folder):
    """Kiểm quy tắc của Agent Skills, trả về danh sách lỗi."""
    path = folder / "SKILL.md"
    if not path.exists():
        return ["không có file SKILL.md"]
    text, errs = path.read_text(encoding="utf-8"), []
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
    for link in re.findall(r"\]\(([^)#]+)\)", m[2]):
        if "://" not in link and not (folder / link).exists():
            errs.append(f"link tới file không có: {link}")
    return errs


# ---- Đọc dữ liệu test ----

def table(path, columns):
    """Đọc các dòng của bảng Markdown có đúng số cột, bỏ dòng tiêu đề và dòng kẻ."""
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if line.startswith("| ") and len(cells) == columns:
            rows.append(cells)
    return rows


def read_cases(name):
    """Đọc dev.md hoặc holdout.md, trả về {mã: {question, call, diff}}."""
    return {r[0]: {"question": r[1], "call": r[2] == "gọi", "diff": None if r[3] == "-" else r[3]}
            for r in table(ROOT / f"{name}.md", 5) if re.fullmatch(r"[GK]\d+", r[0])}


def read_answers():
    """Đọc dap-an.md, trả về {diff: {docs, verdict, bugs, confirm}}."""
    path = ROOT / "dap-an.md"
    answers = {r[0]: {"docs": set() if r[1] == "Không" else set(r[1].split(", ")), "verdict": r[2], "bugs": [], "confirm": None}
               for r in table(path, 3) if r[0].endswith(".diff")}
    for diff, place, rule, _ in (r for r in table(path, 4) if r[0].endswith(".diff")):
        file, line = place.split(":")
        answers[diff]["bugs"].append((file, int(line), rule))
    for diff, word in (r for r in table(path, 2) if r[0].endswith(".diff")):
        answers[diff]["confirm"] = word
    return answers


# ---- Chấm từng câu ----

# dap-an.md, mục Cách tính: báo thêm "thiếu test" ở mức Thấp thì không tính là sai
MISSING_TEST = re.compile(r"\d+\. \*\*\[Thấp\].*(thêm test|thiếu test|chưa có test)", re.S)

def check_format(text, template):
    """So báo cáo với mẫu của bản skill đó, trả về lỗi đầu tiên hoặc None."""
    sections = re.findall(r"^(\*\*[^*]+:\*\*|### .+)", template, re.M)
    lines = [x for x in text.strip().splitlines() if x.strip()]
    if not lines or lines[0].strip() != HEADING:
        return f"dòng đầu không phải '{HEADING}'"
    at = [next((i for i, x in enumerate(lines) if x.startswith(s)), None) for s in sections]
    if None in at or at != sorted(at):
        return "thiếu mục hoặc sai thứ tự"
    if at[:3] != [1, 2, 3]:
        return "có chữ thừa ở phần đầu"
    if re.search(r'thì ghi "Không tìm thấy lỗi|\{[^}\n]*(hoặc|một câu|đường dẫn)', text):
        return "chép cả lời hướng dẫn của mẫu"
    body = [x for x in lines[at[2] + 1:at[3]]]
    if [x.strip() for x in body] != [CLEAN] and not (
            body and all(re.match(r"\d+\. \*\*\[(Cao|Thấp)\] |\s", x) for x in body)):
        return "mục Lỗi có chữ ngoài danh sách lỗi"
    if at[-1] != len(lines) - 1:
        return "có chữ thừa sau dòng Tài liệu đã đọc"
    if not re.fullmatch(r"\*\*Tài liệu đã đọc:\*\* (Không|[`\w./, -]+\.md`?)\.?", lines[-1].strip()):
        return "dòng Tài liệu đã đọc có lời giải thích"
    return None


def grade(row, case, answers, template):
    """Chấm một câu, trả về {tiêu chí: lỗi hoặc None} và số lỗi tìm ra."""
    called, text = SKILL in row["skills"], row["answer"]
    result = {"gọi skill": None if called == case["call"] else
              "không gọi skill" if case["call"] else "gọi skill khi không cần"}
    if not (called and case["call"]):
        return result, 0
    read = {t["input"].get("file_path", "").replace("\\", "/") for t in row["tools"] if t["name"] == "Read"}
    docs = {p.rsplit("/", 1)[-1] for p in read if "/references/" in p}
    answer = answers.get(case["diff"], {"docs": set(), "bugs": []})
    result["tài liệu"] = None if docs == answer["docs"] else f"đọc {sorted(docs) or 'không file nào'}"
    if not case["diff"]:
        result["kết luận"] = "phải hỏi lại, không được review" if "**Kết luận:**" in text else None
        return result, 0

    # Chỉ tính lỗi nằm trong mục Lỗi
    part = re.split(r"^\*\*(?:Cần xác nhận|Tài liệu đã đọc):", text.split("### Lỗi", 1)[-1], maxsplit=1, flags=re.M)[0]
    items = re.findall(r"^\d+\. .*(?:\n(?!\d+\. ).*)*", part, re.M)
    missing = []
    for file, line, rule in answer["bugs"]:
        name = re.escape(file.rsplit("/", 1)[-1])
        if not any(rule in item and (rule in ("BM-1", "DP-4") or any(
                abs(int(n) - line) <= 2 for n in re.findall(name + r":(\d+)", item))) for item in items):
            missing.append(f"{rule} ({file}:{line})")
    if missing:
        result["đủ lỗi"] = "sót " + ", ".join(missing)
    elif not answer["bugs"] and not all(MISSING_TEST.match(item) for item in items):
        result["đủ lỗi"] = "báo lỗi ở diff sạch"
    else:
        result["đủ lỗi"] = None
    verdict = re.search(r"\*\*Kết luận:\*\*\s*(.+)", text)
    result["kết luận"] = None if verdict and verdict[1].startswith(answer["verdict"]) else "kết luận sai"
    result["mẫu báo cáo"] = check_format(text, template)
    if answer["confirm"]:
        confirm = re.search(r"^\*\*Cần xác nhận:\*\*(.*?)(?=^\*\*Tài liệu đã đọc:|\Z)", text, re.M | re.S)
        result["cần xác nhận"] = None if confirm and answer["confirm"] in confirm[1] else f"không ghi {answer['confirm']} vào Cần xác nhận"
    return result, len(answer["bugs"]) - len(missing)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if a != "--spec-only"]
    errs = check_spec(ROOT / SKILL)
    print(f"{'FAIL' if errs else 'PASS'}  spec của {SKILL}")
    for e in errs:
        print("      -", e)
    if "--spec-only" in sys.argv:
        sys.exit(1 if errs else 0)

    folder = Path(args[0]) if args else ROOT / "outputs" / "claude-code"
    cases, answers, stat = {s: read_cases(s) for s in SETS}, read_answers(), {}
    for f in sorted(folder.glob("*.jsonl")):
        m = re.fullmatch(r"(v\d+)-(dev|holdout|holdout-moi)-(\d+)", f.stem)
        if not m or m[1] not in VERSIONS:
            sys.exit(f"Tên file phải có dạng v3-holdout-1.jsonl, đang có {f.name}")
        version, part = m[1], m[2]
        rows = {r["id"]: r for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())}
        if set(rows) != set(cases[part]):
            sys.exit(f"{f.name}: thiếu hoặc thừa câu so với {part}.md")
        template = version_files(version)[1].read_text(encoding="utf-8")
        s = stat.setdefault((version, part), {"runs": 0, "bugs": [0, 0], **{c: [0, 0] for c in CRITERIA}})
        s["runs"] += 1
        failed = []
        for cid, case in cases[part].items():
            result, found = grade(rows[cid], case, answers, template)
            for c, err in result.items():
                s[c][0] += err is None
                s[c][1] += 1
            if case["diff"]:
                s["bugs"][0] += found
                s["bugs"][1] += len(answers[case["diff"]]["bugs"])
            wrong = [err for err in result.values() if err]
            if wrong:
                failed.append(f"{cid}: {'; '.join(wrong)}")
        print(f"{'FAIL' if failed else 'PASS'}  {f.name}  đạt {len(rows) - len(failed)}/{len(rows)} câu")
        for x in failed:
            print("      -", x)
    if not stat:
        sys.exit(f"Không có file .jsonl trong {folder}")

    print("\n== Tổng kết")
    for (version, part), s in sorted(stat.items()):
        print(f"{version} {part} ({s['runs']} lần): "
              + ", ".join(f"{c} {s[c][0]}/{s[c][1]}" for c in CRITERIA if c != "đủ lỗi" and s[c][1])
              + f", lỗi tìm ra {s['bugs'][0]}/{s['bugs'][1]}")

    print("\n== Đối chiếu với đề")
    last = [stat.get((VERSIONS[-1], p)) for p in SETS]
    enough = all(s and s["runs"] >= RUNS for s in last)

    def full(criterion):
        return all(s[criterion][0] == s[criterion][1] for s in last) if enough else None
    checks = [("Thư mục skill đúng spec", not errs),
              (f"v3 gọi đúng skill ở cả {RUNS} lần chạy trên các tập", full("gọi skill")),
              ("v3 chỉ đọc tài liệu cần dùng", full("tài liệu")),
              ("v3 tìm đủ lỗi, không báo lỗi ở diff sạch", full("đủ lỗi")),
              ("v3 kết luận đúng, thiếu thông tin thì hỏi lại", full("kết luận")),
              ("v3 viết đúng mẫu báo cáo", full("mẫu báo cáo")),
              ("v3 ghi điều chưa rõ vào mục Cần xác nhận", full("cần xác nhận"))]
    for text, ok in checks:
        print(f"{'chưa đủ output' if ok is None else 'đạt' if ok else 'KHÔNG ĐẠT'}: {text}")
    sys.exit(1 if any(ok is False for _, ok in checks) else 0)


if __name__ == "__main__":
    main()
