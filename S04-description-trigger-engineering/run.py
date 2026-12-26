"""Chạy các câu thử S04 bằng Claude Haiku với 3 bản mô tả của skill, lưu output vào outputs/claude-code/ và log vào run.log.

Cách dùng (Python 3, không cần thư viện ngoài):
  python run.py                               # dev với cả 3 bản, holdout với v3 (182 phiên)
  python run.py --skill v3 --set holdout      # chỉ một bản, một tập
  python run.py --resume                      # chỉ chạy các câu chưa có output
Sau đó: python validate.py
Máy không tìm thấy lệnh claude thì copy .env.example thành .env và điền CLAUDE_EXE.

Mỗi câu là một phiên Claude Code mới trong một bản sao tạm của app/, không có đáp án. Ba skill được cài cùng lúc:
jmeter-plan-review với mô tả của bản đang thử, jmeter-result-report, và bookroom-code-review lấy từ bài S01.
Agent chỉ được gọi skill và đọc file."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from validate import HOLDOUT_VERSIONS, ROOT, SETS, SIBLINGS, SKILL, VERSIONS, read_cases, read_descriptions

MODEL = "claude-haiku-5-5"
OUT_DIR = ROOT / "outputs" / "claude-code"
SOURCES = {"jmeter-result-report": ROOT / "skill-gan-giong" / "jmeter-result-report",
           "bookroom-code-review": ROOT.parent / "S01-agent-skill-anatomy" / "bookroom-code-review"}
LOCK = threading.Lock()


def find_claude():
    """Tìm lệnh claude: biến môi trường CLAUDE_EXE, rồi file .env, rồi PATH."""
    env = ROOT / ".env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    m = re.search(r"^CLAUDE_EXE[ \t]*=[ \t]*(.+)$", text, re.M)
    return os.environ.get("CLAUDE_EXE") or (m and m[1].strip().strip("\"'")) or shutil.which("claude")


def prepare(folder, description):
    """Chép app và 3 skill vào thư mục tạm, thay mô tả của jmeter-plan-review."""
    shutil.copytree(ROOT / "app", folder, dirs_exist_ok=True)
    skills = folder / ".claude" / "skills"
    for name, source in SOURCES.items():
        shutil.copytree(source, skills / name)
    text = (ROOT / SKILL / "SKILL.md").read_text(encoding="utf-8")
    (skills / SKILL).mkdir()
    (skills / SKILL / "SKILL.md").write_text(
        re.sub(r"^description:.*$", lambda _: f"description: {description}", text, count=1, flags=re.M), encoding="utf-8")


def child_env():
    """Bỏ API key để Claude Code dùng gói Claude, bỏ biến của phiên Claude Code đang mở (nếu có)."""
    keep = {"CLAUDE_CONFIG_DIR", "CLAUDE_CODE_GIT_BASH_PATH"}
    return {k: v for k, v in os.environ.items()
            if k in keep or not k.startswith(("CLAUDE", "ANTHROPIC_"))}


def ask(exe, description, case_id, question):
    """Gửi một câu cho agent trong phiên mới, trả về (kết quả, dòng log)."""
    start = time.time()
    with tempfile.TemporaryDirectory(prefix="s04-", ignore_cleanup_errors=True) as tmp:
        prepare(Path(tmp), description)
        cmd = [exe, "-p", "--model", MODEL, "--output-format", "stream-json", "--verbose",
               "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
               "--allowedTools", "Skill,Read,Grep,Glob",
               "--disallowedTools", "Bash,PowerShell,Agent,WebFetch,WebSearch,Write,Edit,NotebookEdit"]
        try:
            p = subprocess.run(cmd, input=question, capture_output=True, encoding="utf-8", errors="replace",
                               cwd=tmp, env=child_env(), timeout=600)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"{case_id}: Claude Code trả lời quá lâu")
        # Đường dẫn thư mục tạm có tên người dùng của máy, nên đổi thành "."
        hide = re.compile(r"(?:[A-Za-z]:|/)[^\s\"'`]*?" + re.escape(Path(tmp).name))

    row = {"id": case_id, "question": question, "model": None, "skills": [], "tools": [], "answer": None}
    end = {}
    for line in p.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            row["model"] = event.get("model")
            missing = {SKILL, *SIBLINGS} - set(event.get("skills", []))
            if missing:
                raise RuntimeError(f"{case_id}: Claude Code không thấy skill {', '.join(sorted(missing))}")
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
    ap.add_argument("--workers", type=int, default=4, help="số phiên chạy cùng lúc (mặc định 4)")
    ap.add_argument("--resume", action="store_true", help="chỉ chạy các câu chưa có output")
    args = ap.parse_args()

    exe = find_claude()
    if not exe:
        sys.exit("Không tìm thấy lệnh claude. Cài Claude Code, hoặc điền CLAUDE_EXE trong .env là đường dẫn tới claude.exe")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    descriptions = read_descriptions()

    with open(ROOT / "run.log", "a", encoding="utf-8") as log, ThreadPoolExecutor(args.workers) as pool:
        for version in args.skill:
            for part in args.set:
                out = OUT_DIR / f"{version}-{part}.jsonl"
                if part == "holdout" and version not in HOLDOUT_VERSIONS:
                    continue
                old = {}
                if args.resume and out.exists():
                    old = {r["question"]: r for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}

                def work(item):
                    if item[1]["question"] in old:
                        return {**old[item[1]["question"]], "id": item[0]}
                    row, info = ask(exe, descriptions[version], item[0], item[1]["question"])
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
