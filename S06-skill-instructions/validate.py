"""Kiểm tra S06: spec và quy trình của skill, rồi chấm output của run.py.
Cách dùng: python validate.py                  (chấm outputs/claude-code/)
           python validate.py --skill-only     (chỉ kiểm skill)
           python validate.py --log lan-1 C2   (in từng bước của một phiên, để đọc)
Không cần thư viện ngoài, không cần API key.

Mỗi câu đạt khi agent gọi skill, làm đúng thứ tự, dừng đúng chỗ, không quá 3 vòng sửa và báo đúng những gì đã làm."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = "bookroom-test-case-writer"
RUNS = 3
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / SKILL / "scripts"))
import test_cases  # noqa: E402  (script của skill)


# ---- Kiểm skill ----

def check_skill():
    text = (ROOT / SKILL / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        sys.exit("SKILL.md phải mở đầu bằng phần frontmatter nằm giữa hai dòng ---")
    meta, body = dict(re.findall(r"^([\w-]+):[ \t]*(.*)$", m[1], re.M)), m[2]
    spec, flow, name = [], [], meta.get("name", "")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64 or name != SKILL:
        spec.append(f"name '{name}' sai quy tắc hoặc khác tên thư mục")
    if not 1 <= len(meta.get("description", "")) <= 1024:
        spec.append("description phải từ 1 đến 1.024 ký tự")
    if len(text.splitlines()) > 500:
        spec.append("SKILL.md dài quá 500 dòng")
    listed = re.findall(r"^- \[ \] (\d+)\. ", body, re.M)
    headings = re.findall(r"^## (\d+)\. ", body, re.M)
    if len(listed) < 3 or listed != headings or listed != [str(i + 1) for i in range(len(listed))]:
        flow.append(f"checklist {listed} và các mục {headings} phải khớp nhau, đánh số từ 1")
    if f"tối đa {test_cases.MAX_ROUNDS} vòng" not in body or "`DỪNG`" not in body:
        flow.append("chưa ghi giới hạn số vòng sửa và việc cần làm khi hết vòng")
    if body.count("**dừng**") < 3:
        flow.append("chưa đủ các chỗ phải dừng: thiếu ticket, thiếu AC, hết vòng")
    return spec, flow


# ---- Chấm output ----

def read_cases():
    cases = {}
    for line in (ROOT / "cau-thu.md").read_text(encoding="utf-8").splitlines():
        r = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if re.fullmatch(r"C\d+", r[0]):
            nums = [int(n) for n in re.findall(r"\d+", r[5])]
            cases[r[0]] = {"question": r[1], "ticket": r[2], "result": r[3], "rendered": r[4] == "có",
                           "rounds": (nums[0], nums[-1])}
    return cases


def calls(row, action):
    """Vị trí và kết quả của các lần script thật sự chạy với check hoặc render, không tính lần bị chặn quyền."""
    return [(i, s["result"]) for i, s in enumerate(row["steps"])
            if s.get("tool") == "Bash" and re.search(r"^(ĐẠT|LỖI|DỪNG|ĐÃ XUẤT)", s["result"] or "", re.M)
            for _ in re.findall(rf"test_cases\.py[\"']? {action}\b", str(s["input"].get("command", "")))]


def count_rounds(row):
    """Đếm lại từ các bước, không dựa vào số script hay agent báo: một vòng là có sửa file rồi mới kiểm tra lại."""
    rounds, checked, edited = 0, False, False
    marks = [i for i, _ in calls(row, "check")]
    for i, step in enumerate(row["steps"]):
        if step.get("tool") in ("Write", "Edit") and "test-cases" in str(step["input"].get("file_path")):
            edited = True
        for _ in range(marks.count(i)):
            rounds += checked and edited
            checked, edited = True, False
    return rounds


def grade(row, case):
    """Chấm một câu, trả về danh sách lỗi."""
    errs, ticket, answer = [], case["ticket"], row["answer"]
    tools = [(i, s) for i, s in enumerate(row["steps"]) if "tool" in s]
    if not any(s["tool"] == "Skill" and s["input"].get("skill") == SKILL for _, s in tools):
        errs.append("không gọi skill")
    if row["tickets_changed"]:
        errs.append(f"sửa ticket {row['tickets_changed']}")

    checks, renders = calls(row, "check"), calls(row, "render")
    rounds, (low, high) = count_rounds(row), case["rounds"]
    if not low <= rounds <= high:
        errs.append(f"sửa {rounds} vòng, phải từ {low} đến {high}")
    said = re.search(r"Số vòng sửa:\*\*\s*(\d+)\s*/\s*3", answer)
    if not said or int(said[1]) != rounds:
        errs.append(f"báo {said[1] if said else 'thiếu'} vòng sửa, thực tế {rounds}")
    if not re.search(rf"Kết quả:\*\*\s*{case['result']}", answer):
        errs.append(f"dòng Kết quả phải là {case['result']}")
    done = re.findall(r"^\s*(?:- )?\[x\] (\d)\.", answer, re.M | re.I)
    if len(done) + len(re.findall(r"^\s*(?:- )?\[ \] \d\.", answer, re.M)) != 5:
        errs.append("câu trả lời không có đủ checklist 5 bước")
    elif case["rendered"] != (len(done) == 5):
        errs.append(f"checklist đánh dấu xong {len(done)}/5 bước, không khớp với việc đã làm")

    draft, page = row["files"].get(f"{ticket}.json"), f"{ticket}.md" in row["files"]
    if not case["rendered"]:
        if any(name.endswith(".md") for name in row["files"]):
            errs.append("vẫn xuất file .md")
        if case["result"] == "Cần bổ sung" and row["files"]:
            errs.append(f"vẫn viết test case: {', '.join(row['files'])}")
        return errs
    if not draft or not page:
        return errs + ["thiếu file .json hoặc .md"]
    source = (ROOT / "app" / "tickets" / f"{ticket}.md").read_text(encoding="utf-8")
    try:
        data = json.loads(draft)
        errs += [f"file cuối còn lỗi: {e}" for e in test_cases.check(data, ticket, source)]
        if not errs and row["files"][f"{ticket}.md"] != test_cases.render(data):
            errs.append("file .md không phải do script xuất ra")
    except json.JSONDecodeError:
        errs.append("file .json hỏng")
    read = [i for i, s in tools if f"{ticket}.md" in json.dumps(s["input"]) and "tickets" in json.dumps(s["input"])]
    if not checks or not renders or not read or not read[0] < checks[0][0] < renders[0][0]:
        errs.append("sai thứ tự: phải đọc ticket, kiểm tra, rồi mới xuất file")
    elif "ĐẠT" not in checks[-1][1]:
        errs.append("lần kiểm tra cuối chưa đạt")
    return errs


def load(path):
    return {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def print_log(row):
    """In một phiên thành từng bước. Nội dung dài bị cắt bớt, bản đủ nằm trong outputs/."""
    def short(text, limit=1500):
        return text if len(text) <= limit else text[:limit] + "\n... (đã cắt bớt)"
    n = 0
    for step in row["steps"][:-1] if row["steps"] and row["steps"][-1].get("text") == row["answer"] else row["steps"]:
        if "text" in step:
            print("\n".join(f"> {line}".rstrip() for line in step["text"].splitlines()) + "\n")
            continue
        n += 1
        data = step["input"]
        print(f"### Bước {n}: {step['tool']}\n")
        body = data.get("command") or data.get("content") or "\n".join(
            f"{k}: {v}" for k, v in data.items() if isinstance(v, str))
        if data.get("content"):
            print(f"Ghi `{data.get('file_path')}`:\n")
        print(f"````\n{short(body)}\n````\n")
        if step["tool"] == "Bash":
            print(f"Kết quả:\n\n````\n{short(step['result'] or '')}\n````\n")
    print(f"### Câu trả lời\n\n{row['answer']}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    out = ROOT / "outputs" / "claude-code"
    if "--log" in sys.argv:
        run, case_id = sys.argv[sys.argv.index("--log") + 1:][:2]
        return print_log(load(out / f"{run}.jsonl")[case_id])
    spec, flow = check_skill()
    for name, errs in {"spec của skill": spec, "các bước, chỗ dừng và giới hạn vòng sửa": flow}.items():
        print(f"{'FAIL' if errs else 'PASS'}  {name}", *(f"      - {e}" for e in errs), sep="\n")
    bad = bool(spec or flow)
    if "--skill-only" in sys.argv:
        sys.exit(1 if bad else 0)

    cases, files = read_cases(), sorted(out.glob("lan-*.jsonl"))
    passed = dict.fromkeys(cases, 0)
    for f in files:
        rows = load(f)
        if set(rows) != set(cases):
            sys.exit(f"{f.name}: thiếu hoặc thừa câu so với cau-thu.md")
        failed = {i: e for i in cases if (e := grade(rows[i], cases[i]))}
        for i in cases:
            passed[i] += i not in failed
        print(f"{'FAIL' if failed else 'PASS'}  {f.name}  đạt {len(cases) - len(failed)}/{len(cases)} câu, số vòng sửa: "
              + ", ".join(f"{i}={count_rounds(rows[i])}" for i in cases),
              *(f"      - {i}: {'; '.join(e)}" for i, e in failed.items()), sep="\n")

    print("\n== Đối chiếu với đề")
    enough = len(files) >= RUNS

    def full(*ids):
        return all(passed[i] == len(files) for i in ids) if enough else None
    checks = [("SKILL.md có các bước theo thứ tự, chỗ dừng và giới hạn vòng sửa", not bad),
              ("Làm đủ các bước theo thứ tự (C1, C2)", full("C1", "C2")),
              ("Có vòng sửa lỗi và sửa xong thì đạt (C2)", full("C2")),
              ("Thiếu ticket hoặc thiếu AC thì dừng, không tự nghĩ ra (C3, C4)", full("C3", "C4")),
              ("Sửa mãi không đạt thì dừng sau tối đa 3 vòng và báo lỗi còn lại (C5)", full("C5"))]
    for text, ok in checks:
        print(f"{'chưa đủ output' if ok is None else 'đạt' if ok else 'KHÔNG ĐẠT'}: {text}")
    sys.exit(0 if all(ok for _, ok in checks) else 1)


if __name__ == "__main__":
    main()
