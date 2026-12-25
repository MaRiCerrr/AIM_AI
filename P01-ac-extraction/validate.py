"""Kiểm tra output P01: JSON hợp lệ, đúng schema, source_quote trích nguyên văn từ ticket.
Cách dùng: python validate.py outputs/          (hoặc outputs_claude_session/)
Không cần thư viện ngoài."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).parent
TOP_KEYS = {"ticket_id", "criteria", "missing_info"}
AC_KEYS = {"id", "given", "when", "then", "source_quote"}


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def check(path):
    errs = []
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return [f"không phải JSON hợp lệ: {e}"]
    if not isinstance(data, dict) or set(data) != TOP_KEYS:
        return [f"key cấp ngoài phải đúng {sorted(TOP_KEYS)}, đang có {sorted(data) if isinstance(data, dict) else type(data).__name__}"]
    tid = data["ticket_id"]
    if tid != path.stem:
        errs.append(f"ticket_id '{tid}' khác tên file '{path.stem}'")
    ticket = ROOT / "tickets" / f"{path.stem}.md"
    source = norm(ticket.read_text(encoding="utf-8")) if ticket.exists() else ""
    if not isinstance(data["missing_info"], list) or not all(isinstance(x, str) for x in data["missing_info"]):
        errs.append("missing_info phải là mảng string")
    if not isinstance(data["criteria"], list):
        return errs + ["criteria phải là mảng"]
    for i, ac in enumerate(data["criteria"], 1):
        tag = f"criteria[{i}]"
        if not isinstance(ac, dict) or set(ac) != AC_KEYS:
            errs.append(f"{tag}: key phải đúng {sorted(AC_KEYS)}")
            continue
        if ac["id"] != f"AC-{i}":
            errs.append(f"{tag}: id phải là AC-{i}, đang là {ac['id']}")
        if ac["given"] is not None and not isinstance(ac["given"], str):
            errs.append(f"{tag}: given phải là string hoặc null")
        for k in ("when", "then", "source_quote"):
            if not isinstance(ac[k], str) or not ac[k].strip():
                errs.append(f"{tag}: {k} phải là string không rỗng")
        if isinstance(ac["source_quote"], str) and norm(ac["source_quote"]) not in source:
            errs.append(f"{tag}: source_quote không có nguyên văn trong ticket: \"{ac['source_quote'][:60]}\"")
    if not data["criteria"] and not data["missing_info"]:
        errs.append("criteria rỗng thì missing_info phải nêu lý do")
    return errs


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "outputs")
    files = sorted(folder.glob("*.json"))
    if not files:
        sys.exit(f"Không có file .json trong {folder}")
    fail = 0
    for f in files:
        errs = check(f)
        n = len(json.loads(f.read_text(encoding="utf-8"))["criteria"]) if not errs else "?"
        print(f"{'PASS' if not errs else 'FAIL'}  {f.name}  (AC: {n})")
        for e in errs:
            print("      -", e)
        fail += bool(errs)
    print(f"\n{len(files) - fail}/{len(files)} file đạt")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
