"""Kiểm tra test case của một ticket và xuất ra file để đọc. Chạy ở thư mục gốc của dự án.
  python test_cases.py check BR-201            in ĐẠT, LỖI (sửa rồi chạy lại) hoặc DỪNG (đã hết số vòng sửa)
  python test_cases.py check BR-201 --lam-lai  đếm lại từ đầu, chỉ dùng khi người dùng nhờ sửa tiếp sau khi DỪNG
  python test_cases.py render BR-201           chỉ khi đã đạt, ghi test-cases/BR-201.md theo assets/test-cases.md
Script tự đếm vòng sửa trong test-cases/.vong-sua.json: mỗi lần kiểm tra một bản đã sửa là một vòng.
Mã thoát: 0 đạt, 1 còn lỗi hoặc phải dừng, 2 không chạy được."""
import hashlib, json, re, sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "test-cases.md"
TEXT_FIELDS = ["id", "ac", "type", "title", "precondition", "expected"]
MAX_ROUNDS = 3
TYPES = ["positive", "negative", "boundary"]
VAGUE = ["bình thường", "thành công", "như mong đợi", "hoạt động đúng", "chính xác", "phù hợp"]


def read_criteria(ticket_text):
    """Lấy {AC-1: nội dung} từ mục Acceptance criteria của ticket."""
    part = re.split(r"^## Acceptance criteria\s*$", ticket_text, flags=re.M)
    return dict(re.findall(r"^- (AC-\d+): (.+)$", part[1], re.M)) if len(part) == 2 else {}


def check_shape(data, ticket):
    """Kiểm cấu trúc trước. Còn sai cấu trúc thì chưa kiểm được nội dung."""
    if not isinstance(data, dict) or set(data) != {"ticket", "cases", "questions"}:
        return ["file phải có đúng ba trường: ticket, cases, questions"]
    errs = [] if data["ticket"] == ticket else [f"ticket phải là {ticket}"]
    if not isinstance(data["questions"], list) or not all(isinstance(q, str) and q.strip() for q in data["questions"]):
        errs.append("questions phải là danh sách câu hỏi, không có thì để []")
    if not isinstance(data["cases"], list) or not data["cases"]:
        return errs + ["cases phải có ít nhất một ca"]
    for i, case in enumerate(data["cases"], 1):
        want = f"TC-{i:02d}"
        if not isinstance(case, dict):
            errs.append(f"ca thứ {i}: phải là một object")
            continue
        if case.get("id") != want:
            errs.append(f"ca thứ {i}: id phải là {want}, đang là {case.get('id')}")
        errs += [f"{want}: thiếu {f}" for f in TEXT_FIELDS if not isinstance(case.get(f), str) or not case[f].strip()]
        errs += [f"{want}: thừa trường {f}" for f in case if f not in TEXT_FIELDS + ["steps"]]
        if case.get("type") and case["type"] not in TYPES:
            errs.append(f"{want}: type phải là {', '.join(TYPES)}, đang là {case['type']}")
        steps = case.get("steps")
        if not isinstance(steps, list) or not steps or not all(isinstance(s, str) and s.strip() for s in steps):
            errs.append(f"{want}: steps phải là danh sách các bước")
    return errs


def check_content(data, ticket_text):
    errs, criteria, cases = [], read_criteria(ticket_text), data["cases"]
    for case in cases:
        if case["ac"] not in criteria:
            errs.append(f"{case['id']}: {case['ac']} không có trong ticket")
        errs += [f"{case['id']}: expected viết chung chung \"{w}\", hãy ghi điều nhìn thấy được"
                 for w in VAGUE if w in case["expected"].lower()]
        errs += [f"{case['id']}: \"{q}\" không có trong ticket. Bỏ ngoặc kép và ghi vào questions nếu ticket chưa nói rõ"
                 for q in re.findall(r"[\"“]([^\"“”]+)[\"”]", case["expected"]) if q not in ticket_text]
    for ac, text in criteria.items():
        types = [c["type"] for c in cases if c["ac"] == ac]
        if not types:
            errs.append(f"{ac}: chưa có ca nào")
        elif re.search(r"\d", text) and "boundary" not in types:
            errs.append(f"{ac}: có con số giới hạn nhưng chưa có ca boundary nào")
    if not any(c["type"] == "negative" for c in cases):
        errs.append("cả ticket chưa có ca negative nào")
    return errs


def check(data, ticket, ticket_text):
    """Trả về danh sách lỗi, rỗng là đạt."""
    return check_shape(data, ticket) or check_content(data, ticket_text)


def render(data):
    def cell(text):
        return text.replace("|", "\\|").replace("\n", " ")
    rows = ["| " + " | ".join([c["id"], c["ac"], c["type"], cell(c["title"]), cell(c["precondition"]),
                               "<br>".join(f"{i}. {cell(s)}" for i, s in enumerate(c["steps"], 1)),
                               cell(c["expected"])]) + " |" for c in data["cases"]]
    text = TEMPLATE.read_text(encoding="utf-8").replace("{{TICKET}}", data["ticket"])
    return text.replace("{{CASES}}", "\n".join(rows)).replace(
        "{{QUESTIONS}}", "\n".join(f"- {q}" for q in data["questions"]) or "Không có.")


def count_round(ticket, text, restart):
    """Trả về số vòng đã sửa. Kiểm tra lại mà chưa sửa gì thì không tính thêm vòng."""
    path = Path("test-cases") / ".vong-sua.json"
    state = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    mark, old = hashlib.sha256(text.encode()).hexdigest()[:12], None if restart else state.get(ticket)
    rounds = 0 if not old else old["rounds"] + (old["mark"] != mark)
    state[ticket] = {"rounds": min(rounds, MAX_ROUNDS + 1), "mark": mark}
    path.write_text(json.dumps(state), encoding="utf-8")
    return rounds


def finish(ticket):
    """Đã xuất file thì bỏ số đếm, lần sau làm ticket này sẽ đếm từ đầu."""
    path = Path("test-cases") / ".vong-sua.json"
    if path.is_file():
        state = json.loads(path.read_text(encoding="utf-8"))
        state.pop(ticket, None)
        path.write_text(json.dumps(state), encoding="utf-8") if state else path.unlink()


def stop(message, code=2):
    print(message)
    sys.exit(code)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args, restart = [a for a in sys.argv[1:] if a != "--lam-lai"], "--lam-lai" in sys.argv
    if len(args) != 2 or args[0] not in ("check", "render") or not re.fullmatch(r"BR-\d+", args[1]):
        stop("KHÔNG CHẠY ĐƯỢC: cách dùng là test_cases.py check BR-201 hoặc test_cases.py render BR-201")
    action, ticket = args
    source, draft = Path("tickets") / f"{ticket}.md", Path("test-cases") / f"{ticket}.json"
    for path in (source, draft):
        if not path.is_file():
            stop(f"KHÔNG CHẠY ĐƯỢC: không có file {path.as_posix()}")
    ticket_text = source.read_text(encoding="utf-8")
    if not read_criteria(ticket_text):
        stop(f"KHÔNG CHẠY ĐƯỢC: {source.as_posix()} chưa có acceptance criteria")
    text = draft.read_text(encoding="utf-8-sig")
    try:
        data = json.loads(text)
        errs = check(data, ticket, ticket_text)
    except json.JSONDecodeError as e:
        errs = [f"{draft.as_posix()} không phải JSON hợp lệ, dòng {e.lineno}: {e.msg}"]
    listed = "\n".join(f"- {e}" for e in errs)
    if action == "render" and errs:
        stop(f"CHƯA XUẤT, còn {len(errs)} lỗi:\n{listed}", 1)
    if action == "check":
        rounds = count_round(ticket, text, restart)
        done = f"Số vòng sửa: {min(rounds, MAX_ROUNDS)}/{MAX_ROUNDS}"
        if rounds > MAX_ROUNDS:
            stop(f"DỪNG. {done}. Đã hết số vòng sửa từ trước, không kiểm tra nữa. Báo người dùng.", 1)
        if not errs:
            stop(f"ĐẠT: {len(data['cases'])} ca, đủ {len(read_criteria(ticket_text))} AC. {done}. Làm tiếp bước 5.", 0)
        if rounds == MAX_ROUNDS:
            stop(f"DỪNG. {done}. Không sửa nữa, không xuất file, báo người dùng {len(errs)} lỗi còn lại:\n{listed}", 1)
        stop(f"LỖI. {done}. Sửa {len(errs)} chỗ sau rồi chạy lại lệnh này:\n{listed}", 1)
    out = draft.with_suffix(".md")
    out.write_text(render(data), encoding="utf-8", newline="\n")
    finish(ticket)
    stop(f"ĐÃ XUẤT: {out.as_posix()}", 0)


if __name__ == "__main__":
    main()
