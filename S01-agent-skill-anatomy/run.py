"""Chạy skill S01 bằng Claude Haiku trên dev và holdout, lưu output vào outputs/claude-code/ và log vào run.log.

Cách dùng (Python 3, không cần thư viện ngoài):
  python run.py                               # cả 3 bản skill trên dev và holdout, bản v3 thêm holdout-moi, mỗi câu 3 lần (189 phiên)
  python run.py --skill v3 --set holdout      # chỉ một bản, một tập
  python run.py --resume                      # chạy tiếp, bỏ qua lượt đã có output
Sau đó: python validate.py
Máy không tìm thấy lệnh claude thì copy .env.example thành .env và điền CLAUDE_EXE.

Skill chỉ được gọi bên trong một agent, nên bài này chạy qua Claude Code (lệnh claude), dùng gói Claude
đang đăng nhập và không cần API key. Mỗi câu là một phiên mới trong một thư mục tạm chỉ có skill và các
file diff, không có đáp án. Agent chỉ được đọc file, không được sửa file hay chạy lệnh."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from validate import ROOT, SETS, SKILL, VERSIONS, read_cases, version_files

MODEL = "claude-haiku-5-5"
OUT_DIR = ROOT / "outputs" / "claude-code"
LOCK = threading.Lock()


def find_claude():
    """Tìm lệnh claude: biến môi trường CLAUDE_EXE, rồi file .env, rồi PATH."""
    env = ROOT / ".env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    m = re.search(r"^CLAUDE_EXE[ \t]*=[ \t]*(.+)$", text, re.M)
    return os.environ.get("CLAUDE_EXE") or (m and m[1].strip().strip("\"'")) or shutil.which("claude")


def prepare(folder, version):
    """Chép skill của phiên bản cần chạy và các file diff vào thư mục tạm."""
    skill = folder / ".claude" / "skills" / SKILL
    shutil.copytree(ROOT / SKILL, skill)
    skill_md, template = version_files(version)
    shutil.copy(skill_md, skill / "SKILL.md")
    shutil.copy(template, skill / "assets" / "mau-bao-cao.md")
    for diff in (ROOT / "diffs").glob("*.diff"):
        shutil.copy(diff, folder)


def child_env():
    """Bỏ API key để Claude Code dùng gói Claude, bỏ biến của phiên Claude Code đang mở (nếu có)."""
    keep = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_GIT_BASH_PATH"}
    return {k: v for k, v in os.environ.items()
            if k in keep or not k.startswith(("CLAUDE", "ANTHROPIC_"))}


def ask(exe, version, case_id, question):
    """Gửi một câu cho agent trong phiên mới, trả về (kết quả, dòng log)."""
    start = time.time()
    with tempfile.TemporaryDirectory(prefix="s01-", ignore_cleanup_errors=True) as tmp:
        prepare(Path(tmp), version)
        cmd = [exe, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose",
               "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
               "--allowedTools", "Skill,Read,Grep,Glob",
               "--disallowedTools", "Bash,PowerShell,Write,Edit,Agent"]
        try:
            p = subprocess.run(cmd, input=question, capture_output=True, encoding="utf-8", errors="replace",
                               cwd=tmp, env=child_env(), timeout=600)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"{case_id}: Claude Code trả lời quá lâu")
        # Đường dẫn thư mục tạm có tên người dùng của máy, nên đổi thành "."
        hide = re.compile(r"(?:[A-Za-z]:|/)[^\s\"'`]*?" + re.escape(Path(tmp).name))

    row = {"id": case_id, "model": None, "skills": [], "tools": [], "answer": None}
    end = {}
    for line in p.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            row["model"] = event.get("model")
            if SKILL not in event.get("skills", []):
                raise RuntimeError(f"{case_id}: Claude Code không thấy skill {SKILL}")
        elif event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block["type"] != "tool_use":
                    continue
                if block["name"] == "Skill":
                    row["skills"].append(block["input"].get("skill"))
                args = {k: hide.sub(".", v) if isinstance(v, str) else v for k, v in block["input"].items()}
                row["tools"].append({"name": block["name"], "input": args})
        elif event.get("type") == "result":
            end = event
    if end.get("is_error") or not isinstance(end.get("result"), str):
        error = end.get("result") or p.stderr or p.stdout
        raise RuntimeError(f"{case_id}: Claude Code báo lỗi: {str(error)[:300]}")
    row["answer"] = hide.sub(".", end["result"])
    u = end.get("usage", {})
    tokens_in = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    log = (f"model={row['model']} gọi_skill={','.join(map(str, row['skills'])) or '-'} "
           f"in={tokens_in} out={u.get('output_tokens')} {time.time() - start:.1f}s")
    return row, log


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", choices=VERSIONS, nargs="+", default=VERSIONS)
    ap.add_argument("--set", choices=SETS, nargs="+", default=SETS)
    ap.add_argument("--runs", type=int, default=3, help="số lần chạy mỗi câu (mặc định 3)")
    ap.add_argument("--workers", type=int, default=4, help="số phiên chạy cùng lúc (mặc định 4)")
    ap.add_argument("--resume", action="store_true", help="bỏ qua lượt đã có output")
    args = ap.parse_args()

    exe = find_claude()
    if not exe:
        sys.exit("Không tìm thấy lệnh claude. Cài Claude Code, hoặc điền CLAUDE_EXE trong .env là đường dẫn tới claude.exe")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(ROOT / "run.log", "a", encoding="utf-8") as log, ThreadPoolExecutor(args.workers) as pool:
        for version in args.skill:
            for part in args.set:
                if part == "holdout-moi" and version != VERSIONS[-1]:
                    continue
                for run in range(1, args.runs + 1):
                    out = OUT_DIR / f"{version}-{part}-{run}.jsonl"
                    if args.resume and out.exists():
                        continue

                    def work(item):
                        row, info = ask(exe, version, item[0], item[1]["question"])
                        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {out.stem}/{item[0]} {info}"
                        with LOCK:
                            print(line)
                            log.write(line + "\n")
                            log.flush()
                        return row

                    try:
                        rows = list(pool.map(work, read_cases(part).items()))
                    except RuntimeError as e:
                        pool.shutdown(cancel_futures=True)
                        sys.exit(f"{e}\nCác lượt đã xong vẫn được giữ. Sửa xong thì chạy lại, thêm --resume.")
                    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print("Xong. Kiểm tra: python validate.py")


if __name__ == "__main__":
    main()
