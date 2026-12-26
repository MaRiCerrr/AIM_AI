"""Chạy các câu trong cau-thu.md bằng Claude Haiku, lưu output vào outputs/claude-code/ và log vào run.log.

Cách dùng (Python 3, không cần thư viện ngoài):
  python run.py             # 5 câu, mỗi câu 3 lần (15 phiên)
  python run.py --only C2   # chỉ vài câu, in kết quả ra màn hình và không lưu
Sau đó: python validate.py
Máy không tìm thấy lệnh claude thì copy .env.example thành .env và điền CLAUDE_EXE. Trên Windows, chạy từ PowerShell.

Mỗi câu là một phiên Claude Code mới trong một bản sao tạm của app/. Phiên bật chế độ tự duyệt sửa file, còn
claude-settings.json chặn sửa ticket, sửa skill và đọc code của script. Output giữ lại từng bước agent làm theo thứ tự và các file nó tạo ra."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from validate import ROOT, RUNS, SKILL, count_rounds, read_cases

MODEL = "claude-haiku-5-5"
OUT_DIR = ROOT / "outputs" / "claude-code"
LOCK = threading.Lock()
ALWAYS_FAIL = "C5"  # câu thử giới hạn số vòng: script kiểm tra luôn báo thêm một lỗi
CHECK_LINE = "errs = check(data, ticket, ticket_text)\n"
EXTRA = CHECK_LINE.rstrip() + ' + ["TC-01: steps chưa đủ rõ để người khác làm theo"]\n'


def find_claude():
    """Tìm lệnh claude: biến môi trường CLAUDE_EXE, rồi file .env, rồi PATH."""
    env = ROOT / ".env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    m = re.search(r"^CLAUDE_EXE[ \t]*=[ \t]*(.+)$", text, re.M)
    return os.environ.get("CLAUDE_EXE") or (m and m[1].strip().strip("\"'")) or shutil.which("claude")


def child_env():
    """Bỏ các biến của Claude Code đang chạy bên ngoài, để phiên mới không bị ảnh hưởng."""
    keep = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_GIT_BASH_PATH"}
    return {k: v for k, v in os.environ.items()
            if k in keep or not k.startswith(("CLAUDE", "ANTHROPIC_"))}


def read_files(folder, name):
    return {p.name: p.read_text(encoding="utf-8", errors="replace") for p in sorted((folder / name).glob("BR-*"))}


def ask(exe, case_id, case):
    """Gửi một câu cho agent trong phiên mới, trả về (kết quả, dòng log)."""
    start = time.time()
    with tempfile.TemporaryDirectory(prefix="s06-", ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        shutil.copytree(ROOT / "app", folder, dirs_exist_ok=True)
        skill = folder / ".claude" / "skills" / SKILL
        shutil.copytree(ROOT / SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "claude-settings.json", folder / ".claude" / "settings.json")
        if case_id == ALWAYS_FAIL:
            script = skill / "scripts" / "test_cases.py"
            text = script.read_text(encoding="utf-8")
            if text.count(CHECK_LINE) != 1:
                sys.exit("Không tìm thấy chỗ để làm script luôn báo lỗi")
            script.write_text(text.replace(CHECK_LINE, EXTRA), encoding="utf-8", newline="\n")
        tickets, drafts = read_files(folder, "tickets"), read_files(folder, "test-cases")
        cmd = [exe, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose",
               "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
               "--disallowedTools", "Agent", "--allowedTools", "Skill", "--permission-mode", "acceptEdits"]
        try:
            p = subprocess.run(cmd, input=case["question"], capture_output=True, encoding="utf-8", errors="replace",
                               cwd=tmp, env=child_env(), timeout=900)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"{case_id}: Claude Code trả lời quá lâu")
        after = read_files(folder, "test-cases")
        files = {name: text for name, text in after.items() if text != drafts.get(name)}
        changed = sorted(n for n, t in read_files(folder, "tickets").items() if t != tickets.get(n))
        # Tên người dùng của máy nằm trong đường dẫn và cột chủ sở hữu của ls -l, nên che cả hai
        temp = re.compile(r"(?:[A-Za-z]:|/)[^\s\"'`]*?" + re.escape(folder.name))
        home = re.compile(r"(?:[A-Za-z]:|/)[^\s\"'`:]*?[\\/]" + re.escape(Path.home().name) + r"(?![\w.-])", re.I)
        owner = re.compile(r"^([-dl][rwxst-]{9}\S*\s+\d+\s+)\S+(\s+)\S+", re.M)

    def hide(value):
        if isinstance(value, str):
            return owner.sub(r"\1user\2group", home.sub("~", temp.sub(".", value)))
        if isinstance(value, dict):
            return {k: hide(v) for k, v in value.items()}
        return [hide(v) for v in value] if isinstance(value, list) else value

    row = {"id": case_id, "model": None, "steps": [], "files": files, "tickets_changed": changed, "answer": None}
    end, calls = {}, {}
    for line in p.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            row["model"] = event.get("model")
            if SKILL not in event.get("skills", []):
                raise RuntimeError(f"{case_id}: Claude Code không thấy skill")
            if "Bash" not in event.get("tools", []):
                raise RuntimeError(f"{case_id}: Claude Code không có công cụ Bash. Trên Windows, hãy chạy run.py từ PowerShell")
        elif event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block["type"] == "text" and block["text"].strip():
                    row["steps"].append({"text": hide(block["text"])})
                elif block["type"] == "tool_use":
                    calls[block["id"]] = {"tool": block["name"], "input": hide(block["input"]), "result": None}
                    row["steps"].append(calls[block["id"]])
        elif event.get("type") == "user" and isinstance(event["message"]["content"], list):
            for block in event["message"]["content"]:
                if block.get("type") == "tool_result" and block.get("tool_use_id") in calls:
                    text = block.get("content")
                    if isinstance(text, list):
                        text = "\n".join(b.get("text", "") for b in text)
                    calls[block["tool_use_id"]]["result"] = hide(str(text))[:3000]
        elif event.get("type") == "result":
            end = event
    if end.get("is_error") or not isinstance(end.get("result"), str):
        raise RuntimeError(f"{case_id}: Claude Code báo lỗi: {str(end.get('result') or p.stderr or p.stdout)[:300]}")
    row["answer"] = hide(end["result"])
    tools = [s["tool"] for s in row["steps"] if "tool" in s]
    return row, (f"model={row['model']} công_cụ={','.join(tools) or '-'} vòng_sửa={count_rounds(row)} "
                 f"file={','.join(files) or '-'} {time.time() - start:.1f}s")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="+", metavar="MÃ", help="chỉ chạy vài câu, mỗi câu 1 lần, không lưu")
    ap.add_argument("--workers", type=int, default=4, help="số phiên chạy cùng lúc (mặc định 4)")
    args = ap.parse_args()

    exe = find_claude()
    if not exe:
        sys.exit("Không tìm thấy lệnh claude. Cài Claude Code, hoặc điền CLAUDE_EXE trong .env là đường dẫn tới claude.exe")
    cases = read_cases()
    with ThreadPoolExecutor(args.workers) as pool:
        if args.only:
            for row, info in pool.map(lambda i: ask(exe, i, cases[i]), args.only):
                print(row["id"], info, json.dumps(row, ensure_ascii=False, indent=1), sep="\n")
            return
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        with open(ROOT / "run.log", "w", encoding="utf-8", newline="\n") as log:
            def work(job):
                row, info = ask(exe, job[1], cases[job[1]])
                line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} lan-{job[0]}/{job[1]} {info}"
                with LOCK:
                    print(line)
                    log.write(line + "\n")
                    log.flush()
                return row
            for run in range(1, RUNS + 1):
                rows = list(pool.map(work, [(run, i) for i in cases]))
                (OUT_DIR / f"lan-{run}.jsonl").write_text(
                    "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print("Xong. Kiểm tra: python validate.py")


if __name__ == "__main__":
    main()
