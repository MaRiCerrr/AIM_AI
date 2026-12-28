"""Chạy thật với Gemini một việc từ đầu tới cuối, giữa chừng cố ý tắt ngang và làm hỏng một bước. Ghi log.md và trang-thai/.

Chạy: python chay_thu.py"""
import difflib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import gemini
from agent import FOLDER, GOAL, GOAL_CHECKS
from project import SOURCE, Project, describe

ROOT = Path(__file__).parent
SAVED = ROOT / "trang-thai"
CRASHES = ("chua-bao:1", "dang-sua:2", "vua-bao:3", "dang-luu:4")
SHORT_STEP = 5  # bước này chỉ được 1 lượt nên hỏng, agent phải lập lại kế hoạch


def start(*args):
    """Mỗi lần gọi là một tiến trình mới, nên chỉ biết những gì đã lưu ra file."""
    code = subprocess.run([sys.executable, "-B", "agent.py", *args], cwd=ROOT).returncode
    return code, json.loads((FOLDER / "state.json").read_text(encoding="utf-8"))


def table(state):
    rows = ["| Bước | Việc | Trạng thái | Xong khi |", "|---|---|---|---|"]
    for s in state["steps"]:
        rows.append(f"| {s['id']} | {s['title']} | `{s['status']}` | {'; '.join(map(describe, s['done_when']))} |".replace("\n", " "))
    return "\n".join(rows) + (f"\n\nĐiểm lưu: {state['checkpoint']}. Đã dùng: {state['model_calls']} lần gọi model, "
                              f"{state['tokens']} token. Lập lại kế hoạch: {state['replans']} lần.\n")


def redone(journal):
    """Các bước còn được làm tiếp sau khi đã lưu xong."""
    done, again = set(), set()
    for line in journal:
        step = re.match(r"\S+ Bước (\d+)(, lượt|: XONG)", line)
        if step and step[2] == ": XONG":
            done.add(step[1])
        elif step and step[1] in done:
            again.add(step[1])
    return again


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not gemini.api_key():
        sys.exit("Thiếu GEMINI_API_KEY")
    shutil.rmtree(FOLDER, ignore_errors=True)
    for number, crash in enumerate(CRASHES):
        code, cut = start("--ngat", crash)
        if code != 1 or cut["status"] != "running" or not (FOLDER / "nhat-ky.txt").read_text(encoding="utf-8").count("BỊ TẮT NGANG") == number + 1:
            sys.exit(f"Không ngắt được ở {crash}: {cut['status']}, {cut['reason']}. Giữ nguyên log.md")
        if crash.startswith("dang-sua"):
            first = cut
            shutil.copy(FOLDER / "state.json", FOLDER / "luc-bi-ngat.json")
    code, end = start("--hut-luot", str(SHORT_STEP))
    _, again = start()

    journal = (FOLDER / "nhat-ky.txt").read_text(encoding="utf-8").splitlines()
    sent = (FOLDER / "thong-bao.jsonl").read_text(encoding="utf-8").splitlines()
    keys = [json.loads(line)["key"] for line in sent]
    project = Project(FOLDER / "du-an")
    checks = [
        (f"Bị tắt ngang {len(CRASHES)} lần vẫn làm xong việc", code == 0 and end["status"] == "done"),
        ("Bước đã lưu xong không bị làm lại", not redone(journal)),
        ("Mỗi bước xong báo team đúng một lần", sorted(keys) == sorted(f"{end['run_id']}:{s['id']}" for s in end["steps"] if s["status"] == "done")),
        ("Bước hỏng thì lập lại kế hoạch và làm được", end["replans"] >= 1 and any(s["status"] == "failed" for s in end["steps"])),
        ("Đạt mục tiêu và toàn bộ test đạt", not project.missing(GOAL_CHECKS) and project.test()[0]),
        ("Kết quả giống hệt code gốc trên 500 bộ lịch ngẫu nhiên", project.same_behavior()),
        ("Phần mô tả trong code gốc còn nguyên, import và dòng trống đúng chỗ", not project.damage()),
        ("Gọi lại khi đã xong thì không gọi model", again["model_calls"] == end["model_calls"]),
    ]
    diff = []
    for name in project.files():
        old = (SOURCE / name).read_text(encoding="utf-8") if (SOURCE / name).exists() else ""
        diff += difflib.unified_diff(old.splitlines(), project.text(name).splitlines(), f"truoc/{name}", f"sau/{name}", lineterm="")
    text = "\n".join([
        "# Log refactor nhiều file, bị tắt ngang giữa chừng rồi làm tiếp\n",
        f"`python chay_thu.py`, chạy lúc {time.strftime('%Y-%m-%d %H:%M')}, model {gemini.MODEL}.\n", f"**Mục tiêu:** {GOAL}\n",
        f"Script cố ý tắt ngang agent ở bước 1, 2, 3, 4 và chỉ cho bước {SHORT_STEP} một lượt để bước này hỏng.\n",
        "| Kiểm tra | Kết quả |", "|---|---|", *[f"| {name} | {'Đạt' if ok else 'CHƯA ĐẠT'} |" for name, ok in checks], "",
        "## Kế hoạch lúc bị tắt ngang ở bước 2\n", table(first), "## Kế hoạch khi xong việc\n", table(end),
        "## Nhật ký\n", "```", *journal, "```\n",
        "## Thông báo đã gửi cho team\n", "```", *sent, "```\n", "## Code đã đổi\n", "```diff", *diff, "```\n"])
    if gemini.api_key() in text:
        sys.exit("Log có chứa API key nên không được ghi")
    if not all(ok for _, ok in checks):
        (FOLDER / "log.md").write_text(text, encoding="utf-8", errors="replace", newline="\n")
        sys.exit("Có kiểm tra CHƯA ĐẠT, giữ nguyên log.md. Xem chay/log.md")
    SAVED.mkdir(exist_ok=True)
    shutil.copy(FOLDER / "luc-bi-ngat.json", SAVED)
    shutil.copy(FOLDER / "state.json", SAVED / "sau-khi-xong.json")
    (ROOT / "log.md").write_text(text, encoding="utf-8", errors="replace", newline="\n")
    print("ĐẠT cả", len(checks), "kiểm tra, đã ghi log.md và trang-thai/")


if __name__ == "__main__":
    main()
