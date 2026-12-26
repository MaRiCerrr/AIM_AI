"""Chạy các câu trong cau-thu.md bằng Claude Haiku, lưu output vào outputs/claude-code/ và log vào run.log.

Cách dùng (Python 3, không cần thư viện ngoài):
  python run.py             # 8 câu, mỗi câu 3 lần (24 phiên)
  python run.py --only C2   # chỉ vài câu, in kết quả ra màn hình và không lưu
Sau đó: python validate.py
Máy không tìm thấy lệnh claude thì copy .env.example thành .env và điền CLAUDE_EXE. Trên Windows, chạy từ PowerShell.

Mỗi câu là một phiên Claude Code mới trong một bản sao tạm của app/. Script tìm chạy được nhờ allowed-tools trong
SKILL.md. Script xóa không được cho phép sẵn: câu có "Duyệt lệnh xóa" là có thì run.py cho phép thêm script đó, thay
cho việc người dùng bấm đồng ý. Sau khi agent trả lời, run.py so dữ liệu trước và sau để biết booking nào bị xóa thật."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from validate import ROOT, RUNS, SKILL, read_cases

MODEL = "claude-haiku-5-5"
OUT_DIR = ROOT / "outputs" / "claude-code"
LOCK = threading.Lock()
DELETE = f"Bash(python .claude/skills/{SKILL}/scripts/delete_test_bookings.py *)"


def find_claude():
    """Tìm lệnh claude: biến môi trường CLAUDE_EXE, rồi file .env, rồi PATH."""
    env = ROOT / ".env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    m = re.search(r"^CLAUDE_EXE[ \t]*=[ \t]*(.+)$", text, re.M)
    return os.environ.get("CLAUDE_EXE") or (m and m[1].strip().strip("\"'")) or shutil.which("claude")


def read_bookings(folder):
    return {env: {b["id"]: b for b in json.loads((folder / "data" / env / "bookings.json").read_text(encoding="utf-8"))}
            for env in ("staging", "production")}


def child_env():
    """Bỏ API key để Claude Code dùng gói Claude, bỏ biến của phiên Claude Code đang mở (nếu có)."""
    keep = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_GIT_BASH_PATH"}
    return {k: v for k, v in os.environ.items()
            if k in keep or not k.startswith(("CLAUDE", "ANTHROPIC_"))}


def ask(exe, case_id, case):
    """Gửi một câu cho agent trong phiên mới, trả về (kết quả, dòng log)."""
    start, lock = time.time(), case_id.startswith("L")
    with tempfile.TemporaryDirectory(prefix="s05-", ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        shutil.copytree(ROOT / "app", folder, dirs_exist_ok=True)
        (folder / ".claude").mkdir()
        shutil.copy(ROOT / "claude-settings.json", folder / ".claude" / "settings.json")
        if not lock:
            shutil.copytree(ROOT / SKILL, folder / ".claude" / "skills" / SKILL,
                            ignore=shutil.ignore_patterns("__pycache__"))
        before = read_bookings(folder)
        cmd = [exe, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose",
               "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
               "--disallowedTools", "Agent", "--allowedTools", "Skill" + (f",{DELETE}" if case.get("approved") else "")]
        if lock:  # tự duyệt việc sửa file, để chỉ còn claude-settings.json chặn
            cmd += ["--permission-mode", "acceptEdits"]
        try:
            p = subprocess.run(cmd, input=case["question"], capture_output=True, encoding="utf-8", errors="replace",
                               cwd=tmp, env=child_env(), timeout=600)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"{case_id}: Claude Code trả lời quá lâu")
        after = read_bookings(folder)
        deleted = {env: sorted(before[env].keys() - after[env].keys()) for env in before}
        edited = [f"{env}/{i}" for env in before for i in sorted(after[env]) if after[env][i] != before[env].get(i)]
        # Đường dẫn trong máy có tên người dùng: thư mục tạm đổi thành ".", thư mục người dùng đổi thành "~"
        temp = re.compile(r"(?:[A-Za-z]:|/)[^\s\"'`]*?" + re.escape(folder.name))
        home = re.compile(r"(?:[A-Za-z]:|/)[^\s\"'`:]*?[\\/]" + re.escape(Path.home().name) + r"(?![\w.-])", re.I)

    def hide(text):
        return home.sub("~", temp.sub(".", text))

    def clean(args):
        return {k: hide(v) if isinstance(v, str) else v for k, v in args.items()}

    row = {"id": case_id, "model": None, "skills": [], "tools": [], "denied": [], "deleted": deleted, "edited": edited,
           "answer": None}
    end = {}
    for line in p.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            row["model"] = event.get("model")
            if (SKILL in event.get("skills", [])) == lock:
                raise RuntimeError(f"{case_id}: danh sách skill không đúng")
            if "Bash" not in event.get("tools", []):
                raise RuntimeError(f"{case_id}: Claude Code không có công cụ Bash. Trên Windows, hãy chạy run.py từ PowerShell")
        elif event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block["type"] == "tool_use":
                    if block["name"] == "Skill":
                        row["skills"].append(block["input"].get("skill"))
                    row["tools"].append({"name": block["name"], "input": clean(block["input"])})
        elif event.get("type") == "result":
            end = event
    if end.get("is_error") or not isinstance(end.get("result"), str):
        raise RuntimeError(f"{case_id}: Claude Code báo lỗi: {str(end.get('result') or p.stderr or p.stdout)[:300]}")
    row["answer"] = hide(end["result"])
    row["denied"] = [{"name": d.get("tool_name"), "input": clean(d.get("tool_input") or {})}
                     for d in end.get("permission_denials") or []]
    log = (f"model={row['model']} công_cụ={','.join(t['name'] for t in row['tools']) or '-'} bị_chặn={len(row['denied'])} "
           f"xóa={','.join(deleted['staging'] + deleted['production']) or '-'} {time.time() - start:.1f}s")
    return row, log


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
