"""Kiểm tra output P02: đúng định dạng từng dòng, chấm nhãn theo đáp án, so sánh các phiên bản prompt.
Cách dùng: python validate.py outputs/claude/      (hoặc outputs/gemini/)
Không cần thư viện ngoài, không cần API key.

PASS/FAIL của từng file là về định dạng. Nhãn đúng hay sai nằm ở cột "đúng" và bảng tổng kết."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).parent
PROMPTS = ["v1", "v2", "v3"]
SETS = ["dev", "holdout", "holdout2"]
LABELS = {"ui", "backend", "data", "not_a_bug", "need_info"}
KEYS = {"id", "label", "reason"}
MIN_VALID = 0.9
FINAL = "v3"  # bản nộp


def read_cases(name):
    """Đọc bảng trong file của tập, trả về {mã: {report, label}}."""
    text = (ROOT / f"{name}.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| ([DHK]\d+) \| (.+) \| (\w+) \|$", text, re.M)
    return {cid: {"report": report, "label": label} for cid, report, label in rows}


def check(raw, cases):
    """Trả về ({mã: nhãn} của các dòng hợp lệ, danh sách lỗi, số dòng có nội dung)."""
    labels, errs = {}, []
    lines = [x for x in raw.splitlines() if x.strip()]
    for i, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            errs.append(f"dòng {i}: không phải JSON hợp lệ: {e}")
            continue
        if not isinstance(row, dict) or set(row) != KEYS or not all(isinstance(v, str) for v in row.values()):
            errs.append(f"dòng {i}: phải có đúng các trường {sorted(KEYS)}, kiểu chuỗi")
        elif row["id"] not in cases:
            errs.append(f"dòng {i}: id lạ '{row['id']}'")
        elif row["id"] in labels:
            errs.append(f"dòng {i}: id {row['id']} bị lặp")
        elif row["label"] not in LABELS:
            errs.append(f"dòng {i}: label lạ '{row['label']}'")
        elif not row["reason"].strip():
            errs.append(f"dòng {i}: reason rỗng")
        else:
            labels[row["id"]] = row["label"]
    missing = [cid for cid in cases if cid not in labels]
    if missing:
        errs.append(f"thiếu kết quả hợp lệ cho: {', '.join(missing)}")
    return labels, errs, len(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "outputs" / "claude")
    cases = {name: read_cases(name) for name in SETS}
    results, bad_files = {}, 0
    for f in sorted(folder.glob("*.jsonl")):
        m = re.fullmatch(r"(v\d+)-(dev|holdout2?)-(\d+)", f.stem)
        if not m:
            sys.exit(f"Tên file phải có dạng v3-holdout-1.jsonl, đang có {f.name}")
        name = m[2]
        labels, errs, n_lines = check(f.read_text(encoding="utf-8"), cases[name])
        wrong = [f"{cid} {labels[cid]} (đáp án {c['label']})" for cid, c in cases[name].items()
                 if cid in labels and labels[cid] != c["label"]]
        right = len(labels) - len(wrong)
        total = len(cases[name])
        print(f"{'FAIL' if errs else 'PASS'}  {f.name}  đúng {right}/{total}")
        for e in errs:
            print("      -", e)
        if wrong:
            print("      sai nhãn:", "; ".join(wrong))
        bad_files += bool(errs)
        # Dòng thừa cũng tính là sai định dạng, case bị thiếu cũng vậy
        results.setdefault((m[1], name), []).append(
            {"labels": labels, "right": right, "total": total, "valid": len(labels), "lines": max(n_lines, total)})
    if not results:
        sys.exit(f"Không có file .jsonl trong {folder}")

    print("\n== Tổng kết")
    stat = {}
    for (prompt, name), runs in sorted(results.items()):
        right, total = sum(r["right"] for r in runs), sum(r["total"] for r in runs)
        valid = sum(r["valid"] for r in runs) / sum(r["lines"] for r in runs)
        same = sum(len({r["labels"].get(cid) for r in runs}) == 1 and cid in runs[0]["labels"] for cid in cases[name])
        stat[prompt, name] = {"score": right / total, "valid": valid, "same": same, "runs": len(runs)}
        stable = f", cùng nhãn ở cả {len(runs)} lần {same}/{len(cases[name])} case" if len(runs) > 1 else ""
        print(f"{prompt} {name}: đúng {right}/{total}, dòng hợp lệ {valid:.0%}{stable}")

    print("\n== Đối chiếu với đề")
    dev = stat.get((FINAL, "dev"))
    checks = [(f"{FINAL} có ít nhất 90% dòng hợp lệ trên dev", dev["valid"] >= MIN_VALID if dev else None)]
    for name in SETS[1:]:
        base, last = stat.get(("v1", name)), stat.get((FINAL, name))
        if not last:
            continue
        checks += [
            (f"{FINAL} có ít nhất 90% dòng hợp lệ trên {name}", last["valid"] >= MIN_VALID),
            (f"{FINAL} đúng nhiều hơn v1 trên {name}", last["score"] > base["score"] if base else None),
            (f"{FINAL} cho cùng một nhãn ở cả 3 lần chạy {name}",
             last["same"] == len(cases[name]) if last["runs"] >= 3 else None)]
    for text, ok in checks:
        print(f"{'chưa đủ output' if ok is None else 'đạt' if ok else 'KHÔNG ĐẠT'}: {text}")
    sys.exit(1 if bad_files or any(ok is False for _, ok in checks) else 0)


if __name__ == "__main__":
    main()
