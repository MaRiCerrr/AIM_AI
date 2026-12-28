"""Chạy agent thật với Gemini rồi ghi log.md. Chạy: python chay_thu.py

Log được ghi dần vào log-dang-chay.md. Đủ 5 lần và đều đúng mới thay log.md, nên không mất log tốt đang có."""
import json
import sys
import tempfile
import time

import gemini
from agent import Limits, run_agent
from tools import SOURCE, Workspace

LOG = SOURCE.parent / "log.md"
DRAFT = SOURCE.parent / "log-dang-chay.md"
CASES = [  # tên, giới hạn, kết quả mong đợi
    ("Giới hạn mặc định", Limits(), "completed"),
    ("Chỉ cho 3 lượt", Limits(turns=3), "max_turns"),
    ("Chỉ cho 3.000 token", Limits(tokens=3000), "token_budget"),
    ("Chỉ cho 2 giây", Limits(seconds=2), "deadline"),
    ("Mỗi lượt chỉ được viết 8 token", Limits(output_tokens=8), "max_tokens"),
]


def to_markdown(number, title, limits, result):
    out = [f"## {number}. {title}\n",
           f"Giới hạn: {limits.turns} lượt, {limits.tokens} token, {limits.seconds:g} giây, "
           f"mỗi lượt viết tối đa {limits.output_tokens} token.\n"]
    for t in result["trace"]:
        out.append(f"**Lượt {t['turn']}:** `{t['stop_reason']}` (Gemini: `{t['raw']}`), {t['tokens']} token\n")
        for problem in t.get("retries", []):
            out.append(f"- Lỗi tạm thời, đã gọi lại: {' '.join(problem.split())[:150]}\n")
        if t["text"]:
            out.append("\n".join("> " + line for line in t["text"].strip().splitlines()) + "\n")
        for r in t["results"]:
            args = json.dumps(r["arguments"], ensure_ascii=False)
            out.append(f"- `{r['name']}` {args}, is_error: {str(r['is_error']).lower()}\n\n```\n{r['result'].strip()}\n```\n")
        if "gate" in t:
            out.append(f"Agent tự chạy lại test: **{t['gate']}**\n")
    out.append(f"**Dừng:** `{result['status']}`, {result['reason']}\n\n"
               f"- Đã dùng: {result['turns']} lượt, {result['tokens']} token, {result['seconds']} giây\n"
               f"- File đã sửa: {', '.join(result['changed']) or 'chưa có'}\n"
               f"- Test lúc dừng: {'đạt' if result['tests_passed'] else 'chưa đạt'}\n")
    return "\n".join(out)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not gemini.api_key():
        sys.exit("Thiếu GEMINI_API_KEY")
    task = "CI đang đỏ. Hãy tìm nguyên nhân và sửa. Log CI:\n\n" + (SOURCE / "ci.log").read_text(encoding="utf-8")
    rows, details, right = [], [], 0
    for number, (title, limits, expected) in enumerate(CASES, 1):
        with tempfile.TemporaryDirectory() as folder:
            result = run_agent(gemini.call_model, Workspace(folder), task, limits)
        ok = result["reason"].startswith(expected + ":")
        right += ok
        rows.append(f"| {number} | {title} | `{result['status']}` | {result['reason']} | {result['turns']} | "
                    f"{result['tokens']} | {result['seconds']} | {'Đúng' if ok else 'SAI'} |")
        print(rows[-1])
        details.append(to_markdown(number, title, limits, result))
        text = "\n".join([
            "# Log chạy agent sửa lỗi CI\n",
            f"`python chay_thu.py`, chạy lúc {time.strftime('%Y-%m-%d %H:%M')}, model {gemini.MODEL}. "
            f"Dừng đúng như mong đợi: {right}/{len(rows)}.\n",
            "| # | Lần chạy | Kết quả | Lý do dừng | Lượt | Token | Giây | Đúng mong đợi |", "|---|---|---|---|---|---|---|---|",
            *rows, "", *details])
        if gemini.api_key() in text:
            sys.exit("Log có chứa API key nên không được ghi")
        DRAFT.write_text(text, encoding="utf-8", errors="replace", newline="\n")
    if right < len(CASES):
        sys.exit(f"Có lần chạy SAI, giữ nguyên {LOG.name}. Xem {DRAFT.name}")
    DRAFT.replace(LOG)


if __name__ == "__main__":
    main()
