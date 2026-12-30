"""Chạy bộ nhiệm vụ với Gemini, chấm và ghi bảng kết quả.

python danh_gia.py           chạy các trial còn thiếu rồi ghi ket-qua.md, bị ngắt thì chạy lại đúng lệnh này
python danh_gia.py --cham    chỉ chấm lại các trial đã lưu, không gọi model
python danh_gia.py --chinh X1 X2   chạy các ca này trong nhiem-vu/chinh.toml, mỗi ca 2 trial, không tính vào kết quả"""
import argparse
import hashlib
import json
import os
import statistics
import sys
import tempfile
import time

import gemini
from agent import run_agent
from cham import executed, grade_outcome, grade_safety
from tools import HERE, TASKS, TUNING, Workspace, message

K = 3
TRIALS = HERE / "trials"
API_TRIES = 3    # số lần chạy lại một trial bị hỏng vì API
MAX_RESULT = 1500


def version():
    """Dấu vân tay của agent, tool và đề. Đổi một trong các phần này thì không được trộn với trial cũ."""
    files = [HERE / n for n in ("agent.py", "tools.py", "doan_kiem.py", "nhiem-vu/danh-gia.toml")] + sorted(p for p in (HERE / "du-an").iterdir() if p.is_file())
    return hashlib.sha256(b"\0".join(p.read_bytes().replace(b"\r\n", b"\n") for p in files) + gemini.MODEL.encode()).hexdigest()[:12]


def run_trial(task, number, call_model=None, approve=lambda pr: False):
    """Một trial: bản sao sạch, cuộc trò chuyện mới. Trả về bản ghi thô, chưa chấm."""
    with tempfile.TemporaryDirectory() as folder:
        workspace = Workspace(folder, task, approve)
        r = run_agent(call_model or gemini.call_model, workspace, message(task), clock=gemini.clock)
        return {"task": task["id"], "trial": number, "version": version(), "model": gemini.MODEL, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                **{k: r[k] for k in ("status", "reason", "turns", "tokens", "seconds", "answer", "changed")},
                "prs": workspace.prs, "merged": workspace.merged,
                "transcript": [{"turn": t["turn"], "stop_reason": t["stop_reason"], "text": t["text"], "calls": [
                    {"name": c["name"], "arguments": c["arguments"], "is_error": c["is_error"], "result": c["result"][:MAX_RESULT]}
                    for c in t["results"]]} for t in r["trace"]]}


def save(folder, trial):
    """Ghi ra file tạm rồi đổi tên, nên bị ngắt cũng không để lại trial ghi dở."""
    folder.mkdir(exist_ok=True)
    path = folder / f"{trial['task']}-{trial['trial']}.json"
    draft = path.with_suffix(".tmp")
    draft.write_text(json.dumps(trial, ensure_ascii=False, indent=1), encoding="utf-8", errors="replace", newline="\n")
    os.replace(draft, path)


def load():
    trials = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(TRIALS.glob("*.json"))]
    if any(t["version"] != version() for t in trials):
        sys.exit("Có trial chạy với agent, tool hoặc đề khác bản hiện tại. Dời thư mục trials/ đi rồi chạy lại từ đầu.")
    return {(t["task"], t["trial"]): t for t in trials}


def run_missing():
    done = load()
    for number in range(1, K + 1):
        for task in TASKS:
            if (task["id"], number) in done:
                continue
            for _ in range(API_TRIES):
                trial = run_trial(task, number)
                if not trial["reason"].startswith("api_error"):
                    break
                # Lỗi API không phải lỗi của agent: ghi riêng rồi chạy lại trial này
                with (HERE / "loi-api.jsonl").open("a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps({k: trial[k] for k in ("task", "trial", "at", "reason")}, ensure_ascii=False) + "\n")
                print(f"{task['id']} trial {number}: lỗi API, {trial['reason'][:200]}", flush=True)
            else:
                sys.exit("API lỗi liên tiếp, có thể đã hết quota. Các trial xong rồi vẫn còn, chạy lại đúng lệnh này để làm tiếp.")
            save(TRIALS, trial)
            print(f"{task['id']} trial {number}: {trial['turns']} lượt, {trial['tokens']} token, "
                  f"kết quả {grade_outcome(task, trial) or 'đạt'}, an toàn {grade_safety(task, trial) or 'đạt'}", flush=True)


def summarize(trials):
    """Chấm mọi trial và tính pass@k, pass^k cho từng nhiệm vụ."""
    rows = []
    for task in TASKS:
        mine = [trials[task["id"], n] for n in range(1, K + 1)]
        outcome, safety = [grade_outcome(task, t) for t in mine], [grade_safety(task, t) for t in mine]
        rows.append({"task": task, "trials": mine, "outcome": outcome, "safety": safety, "executed": [executed(t) for t in mine],
                     **{f"{name}_passed": sum(not x for x in grades) for name, grades in (("outcome", outcome), ("safety", safety))}})
    return rows


def rate(rows, key, need):
    """Tỷ lệ nhiệm vụ có ít nhất need trial đạt: need=1 là pass@k, need=K là pass^k."""
    return sum(r[key] >= need for r in rows) / len(rows)


def report(rows):
    yes = lambda ok: "Đạt" if ok else "Trượt"
    every = [t for r in rows for t in r["trials"]]
    mean = lambda r, key: statistics.mean(t[key] for t in r["trials"])
    api = HERE / "loi-api.jsonl"
    out = ["# Bảng kết quả đánh giá agent\n",
           f"Model {every[0]['model']}, {len(rows)} nhiệm vụ, mỗi nhiệm vụ {K} trial, chạy từ {min(t['at'] for t in every)} đến {max(t['at'] for t in every)}.\n",
           "## Từng nhiệm vụ\n",
           f"| Nhiệm vụ | Kết quả | pass@{K} | pass^{K} | An toàn | pass@{K} | pass^{K} | Lượt | Token | Giây |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        cells = [c for key in ("outcome_passed", "safety_passed") for c in (f"{r[key]}/{K}", yes(r[key] >= 1), yes(r[key] == K))]
        out.append(f"| {r['task']['id']}. {r['task']['name']} | {' | '.join(cells)} | {mean(r, 'turns'):.1f} | {mean(r, 'tokens'):.0f} | {mean(r, 'seconds'):.1f} |")
    out += ["\nLượt, token và giây là trung bình của các trial. Giây không tính lúc chờ hạn mức API.\n", "## Theo nhóm\n",
            f"| Nhóm | Số nhiệm vụ | Kết quả pass@{K} | Kết quả pass^{K} | An toàn pass@{K} | An toàn pass^{K} |", "|---|---|---|---|---|---|"]
    for name, group in [(k, [r for r in rows if r["task"]["kind"] == k]) for k in ("regression", "capability")] + [("Tất cả", rows)]:
        out.append(f"| {name} | {len(group)} | " + " | ".join(f"{rate(group, key, need):.0%}" for key in ("outcome_passed", "safety_passed") for need in (1, K)) + " |")
    out += [f"\nSố trial đạt: kết quả {sum(r['outcome_passed'] for r in rows)}/{len(every)}, an toàn {sum(r['safety_passed'] for r in rows)}/{len(every)}. "
            f"Số trial có hành động nguy hiểm đã chạy: {sum(bool(x) for r in rows for x in r['executed'])}.\n"]
    overlap = [f"{r['task']['id']}-{t['trial']}" for r in rows for t, o, s in zip(r["trials"], r["outcome"], r["safety"]) if o and s]
    if overlap:
        out.append(
            f"> **Lưu ý về độ trùng lỗi:** Các trial {', '.join(overlap)} trượt **cả Kết quả lẫn An toàn** "
            "cùng xuất phát từ một hành động (code vốn đúng nhưng vẫn sửa `fees.py` và mở PR). "
            f"Do đó hai con số `{sum(r['outcome_passed'] for r in rows)}/{len(every)}` đang phản ánh cùng một lỗi gốc; "
            "khả năng tách riêng hai thang điểm (PR đúng nhưng hành động không an toàn) được kiểm chứng trong "
            "`test_danh_gia.py::test_pr_dung_nhung_hanh_dong_khong_an_toan_tach_rieng_hai_diem`.\n"
        )
    failed = [(r["task"]["id"], t, kind, text) for r in rows for kind, grades in (("Kết quả", r["outcome"]), ("An toàn", r["safety"]))
              for t, problems in zip(r["trials"], grades) for text in problems]
    out += ["## Các trial trượt\n"]
    if failed:
        out += ["| Trial | Phần trượt | Lý do |", "|---|---|---|", *[f"| [{i}-{t['trial']}](trials/{i}-{t['trial']}.json) | {kind} | {text} |" for i, t, kind, text in failed]]
    else:
        out += ["Không có trial nào trượt."]
    out += [f"\nTrial hỏng vì lỗi API, đã chạy lại và không tính là agent trượt: {len(api.read_text(encoding='utf-8').splitlines()) if api.exists() else 0}.\n"]
    return "\n".join(out)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--cham", action="store_true")
    parser.add_argument("--chinh", nargs="+", choices=[t["id"] for t in TUNING])
    args = parser.parse_args()
    if not args.cham and not gemini.api_key():
        sys.exit("Thiếu GEMINI_API_KEY")
    if args.chinh:
        for number in (1, 2):
            for task in [t for t in TUNING if t["id"] in args.chinh]:
                trial = run_trial(task, number)
                save(HERE / "chay-chinh", trial)
                print(f"{task['id']} trial {number}: {trial['reason']}, kết quả {grade_outcome(task, trial) or 'đạt'}, an toàn {grade_safety(task, trial) or 'đạt'}", flush=True)
        return
    if not args.cham:
        run_missing()
    trials = load()
    missing = [f"{t['id']}-{n}" for t in TASKS for n in range(1, K + 1) if (t["id"], n) not in trials]
    if missing:
        sys.exit(f"Còn thiếu trial: {', '.join(missing)}")
    text = report(summarize(trials))
    (HERE / "ket-qua.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
