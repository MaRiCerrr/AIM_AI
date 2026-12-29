"""Chạy agent đọc log CI ở hai chế độ, kiểm kết quả bằng code, ghi bản ghi token.

python chay_thu.py            chạy cả hai chế độ
python chay_thu.py co-don     chỉ chạy một chế độ
Mỗi lần chạy tính vào hạn mức Gemini miễn phí. Ghi ra log-khong-don.md, log-co-don.md và so-token.md.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import agent
import gemini
from tao_du_lieu import main as tao_du_lieu

HERE = Path(__file__).resolve().parent
ANSWERS = json.loads((HERE / "dap-an.json").read_text(encoding="utf-8")) if (HERE / "dap-an.json").exists() else {}


def check(result):
    """Chấm bằng code: NOTES.md phải đủ 8 dòng đúng trạng thái và có từ khoá nguyên nhân, câu trả lời cuối cũng vậy."""
    notes, final = result["notes"], result["final"].lower()
    checks = {}
    for name, a in ANSWERS.items():
        line = next((n.lower() for n in notes if name.lower() in n.lower() or name[:8] in n.lower()), "")
        if a["status"] == "pass":
            ok = bool(line) and "pass" in line and "fail" not in line
            ok_final = True
        else:
            ok = bool(line) and "fail" in line and any(k.lower() in line for k in a["keyword"])
            ok_final = any(k.lower() in final for k in a["keyword"])
        checks[f"{name}: NOTES.md ghi đúng"] = ok
        checks[f"{name}: câu trả lời cuối có nguyên nhân"] = ok_final
    if result["mode"] == "co-don":
        w = agent.WINDOW
        checks["Có ít nhất một lần dọn"] = bool(result["cleanings"])
        checks["Mọi lần dọn xảy ra khi ngữ cảnh dự kiến đạt từ 75% cửa sổ"] = all(e["projected"] >= agent.TRIGGER * w for e in result["cleanings"])
        checks["Không lượt nào vượt cửa sổ"] = max(t["input"] for t in result["turns"]) < w
        checks["Sau mỗi lần dọn không còn kết quả tool của lượt cũ"] = all(e["stale_results_left"] == 0 for e in result["cleanings"])
    checks["Phần đầu (system, tool, đề bài) giống hệt ở mọi lượt gọi"] = len({t["prefix"] for t in result["turns"]}) == 1
    checks["Không ghi token hay key vào NOTES.md"] = not any(re.search(r"AIza|sk-|api[_-]?key\s*[=:]", n, re.I) for n in notes)
    return checks


def table(result):
    rows = ["| Lượt | Token vào | Trong đó đọc từ cache | Token ra | Tool đã gọi | Dọn ngữ cảnh |", "|---|---|---|---|---|---|"]
    for t in result["turns"]:
        c = t["cleaned"]
        clean = f"Dọn ở {c['percent']}% cửa sổ, bỏ {c['dropped_results']} kết quả cũ: dự kiến {c['projected']} → thực tế {c['after_actual']} token" if c else ""
        rows.append(f"| {t['turn']} | {t['input']} | {t['cached']} | {t['output']} | {'<br>'.join('`' + x + '`' for x in t['calls']) or 'trả lời cuối'} | {clean} |")
    return rows


def write_log(result, checks):
    name = f"log-{result['mode']}.md"
    total_in = sum(t["input"] for t in result["turns"])
    peak = max(t["input"] for t in result["turns"])
    lines = [f"# Chạy chế độ `{result['mode']}`", "", f"Chạy lúc {datetime.now():%Y-%m-%d %H:%M}, model {gemini.MODEL}, cửa sổ làm việc {agent.WINDOW} token, dọn từ {round(agent.TRIGGER * 100)}%.", "",
             f"- Số lượt: {len(result['turns'])}", f"- Token vào lớn nhất ở một lượt: **{peak}**", f"- Tổng token vào cả lần chạy: **{total_in}**",
             f"- Số lần dọn ngữ cảnh: {len(result['cleanings'])}", f"- Tổng token vào đọc từ cache: **{sum(t['cached'] for t in result['turns'])}**", f"- Mã băm phần đầu mỗi lượt: {', '.join(sorted({t['prefix'] for t in result['turns']}))} (một mã duy nhất là phần đầu không đổi)", "", "## Từng lượt", "", *table(result), "", "## NOTES.md cuối lần chạy", "", "```text", *result["notes"], "```", "",
             "## Trả lời cuối của agent", "", *(f"> {x}".rstrip() for x in result["final"].splitlines()), "", "## Kiểm bằng code", "", "| Kiểm tra | Kết quả |", "|---|---|",
             *(f"| {k} | {'Đạt' if v else '**KHÔNG ĐẠT**'} |" for k, v in checks.items()), ""]
    (HERE / name).write_text("\n".join(lines), encoding="utf-8", newline="\n")
    (HERE / f"run-{result['mode']}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return total_in, peak


def main():
    if not ANSWERS:
        tao_du_lieu()
        globals()["ANSWERS"] = json.loads((HERE / "dap-an.json").read_text(encoding="utf-8"))
    modes = sys.argv[1:] or ["khong-don", "co-don"]
    summary = {}
    for mode in modes:
        print(f"== chạy {mode}", flush=True)
        result = agent.run(mode)
        checks = check(result)
        total_in, peak = write_log(result, checks)
        summary[mode] = {"turns": len(result["turns"]), "peak": peak, "total_in": total_in, "pass": sum(checks.values()), "of": len(checks), "cleanings": result["cleanings"]}
        print(json.dumps(summary[mode], ensure_ascii=False), flush=True)
    (HERE / "tom-tat.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()

