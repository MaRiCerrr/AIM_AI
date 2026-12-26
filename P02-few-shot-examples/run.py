"""Chạy prompt P02 trên dev và hai tập holdout, lưu output vào outputs/<provider>/ và log vào run.log.

Cách dùng (Python 3, không cần thư viện ngoài):
  python run.py                                  # Claude, cả 3 prompt, dev 1 lần, mỗi holdout 3 lần
  python run.py --provider gemini                # Gemini
  python run.py --provider claude-code           # Claude qua Claude Code, dùng gói Claude, không cần API key
  python run.py --prompt v3 --set holdout        # chỉ một prompt, một tập
  python run.py --provider gemini --resume       # chạy tiếp, bỏ qua lượt đã có output
Key và model đọc từ file .env cạnh script (hoặc biến môi trường): ANTHROPIC_API_KEY, ANTHROPIC_MODEL,
GEMINI_API_KEY, GEMINI_MODEL. Thiếu key thì lấy key trong ../P01-ac-extraction/.env.
Sau đó: python validate.py outputs/claude/   hoặc   python validate.py outputs/gemini/

Mỗi lượt là một lần gọi model, gửi cả tập và không kèm đáp án. Không bật JSON mode, để ràng buộc
"chỉ trả về các dòng JSON" trong prompt được kiểm tra thật."""
import argparse, json, os, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

from validate import PROMPTS, SETS, read_cases

ROOT = Path(__file__).parent
RUNS = {"dev": 1, "holdout": 3, "holdout2": 3}


def load_env(path, only_keys=False):
    """Đọc file .env (KEY=VALUE). Biến đã đặt sẵn trong môi trường được ưu tiên, giá trị rỗng bị bỏ qua."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if only_keys and not k.endswith("_API_KEY"):
            continue
        if v and not os.environ.get(k):
            os.environ[k] = v


def http(url, body, headers, retries=4):
    """Gọi HTTP. Lỗi tạm thời (429, 5xx, mất kết nối, quá giờ) thì chờ rồi thử lại, lỗi khác thì dừng."""
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"content-type": "application/json", **headers})
        wait = min(60, 5 * 2 ** attempt)
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body_text = e.read().decode(errors="replace")
            error = f"HTTP {e.code}: {body_text[:300]}"
            if "PerDay" in body_text:
                sys.exit(f"Hết quota trong ngày của Gemini.\n{error}\nKhi có quota lại thì chạy cùng lệnh, thêm --resume.")
            if e.code not in (429, 500, 502, 503, 504, 529):
                sys.exit(error)
            retry_after = e.headers.get("retry-after") or ""
            wait = int(retry_after) if retry_after.isdigit() else wait
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            error = f"Không kết nối được tới {url.split('/')[2]}: {e}"
        if attempt == retries:
            sys.exit(f"{error}\nCác output đã có vẫn được giữ. Chạy lại cùng lệnh, thêm --resume để làm tiếp.")
        print(f"  {error[:80]}, chờ {wait}s rồi thử lại ({attempt + 1}/{retries})")
        time.sleep(wait)


def escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def user_message(cases):
    """Chỉ gồm mã và nội dung report. Đáp án không được gửi cho model."""
    rows = [f'<report id="{cid}">{escape(c["report"])}</report>' for cid, c in cases.items()]
    return "<reports>\n" + "\n".join(rows) + "\n</reports>"


def call_claude(key, model, system, user):
    r = http("https://api.anthropic.com/v1/messages",
             {"model": model, "max_tokens": 16000, "system": system,
              "messages": [{"role": "user", "content": user}]},
             {"x-api-key": key, "anthropic-version": "2023-06-01"})
    text = "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
    u = r.get("usage", {})
    return text, r.get("stop_reason"), u.get("input_tokens"), u.get("output_tokens"), r.get("model")


def call_gemini(key, model, system, user):
    r = http(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
             {"system_instruction": {"parts": [{"text": system}]},
              "contents": [{"role": "user", "parts": [{"text": user}]}],
              "generationConfig": {"temperature": 0, "maxOutputTokens": 16000}},
             {"x-goog-api-key": key})
    cand = (r.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
    u = r.get("usageMetadata", {})
    return text, cand.get("finishReason"), u.get("promptTokenCount"), u.get("candidatesTokenCount"), r.get("modelVersion")


def call_claude_code(key, model, system, user):
    """Gọi model qua lệnh claude của Claude Code, dùng gói Claude đang đăng nhập nên không cần API key.

    Tắt hết tool, CLAUDE.md, skill và MCP, thay system prompt mặc định, chạy trong thư mục tạm,
    để model chỉ thấy prompt của bài."""
    exe = os.environ.get("CLAUDE_EXE") or shutil.which("claude")
    if not exe:
        sys.exit("Không tìm thấy lệnh claude. Cài Claude Code, hoặc đặt CLAUDE_EXE trong .env là đường dẫn tới claude.exe")
    # Có API key trong môi trường thì Claude Code dùng key đó thay cho gói Claude
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    with tempfile.TemporaryDirectory() as tmp:
        system_file = Path(tmp) / "system.md"
        system_file.write_text(system, encoding="utf-8")
        cmd = [exe, "-p", "--model", model, "--system-prompt-file", str(system_file), "--tools", "",
               "--safe-mode", "--no-session-persistence", "--output-format", "json"]
        try:
            p = subprocess.run(cmd, input=user, capture_output=True, encoding="utf-8", errors="replace",
                               cwd=tmp, env=env, timeout=600)
        except subprocess.TimeoutExpired:
            sys.exit("Claude Code trả lời quá lâu. Chạy lại cùng lệnh, thêm --resume để làm tiếp.")
    try:
        r = json.loads(p.stdout)
    except json.JSONDecodeError:
        r = {}
    if r.get("is_error") or not isinstance(r.get("result"), str):
        error = r.get("result") or p.stderr or p.stdout
        sys.exit(f"Claude Code báo lỗi: {str(error)[:500]}\nOutput đã có vẫn được giữ. "
                 "Sửa xong thì chạy lại cùng lệnh, thêm --resume.")
    u = r.get("usage", {})
    tokens_in = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return r["result"], r.get("stop_reason"), tokens_in, u.get("output_tokens"), ",".join(r.get("modelUsage", {}))


PROVIDERS = {"claude": (call_claude, "ANTHROPIC", "claude-haiku-5-5"),
             "claude-code": (call_claude_code, "ANTHROPIC", "claude-haiku-5-5"),
             "gemini": (call_gemini, "GEMINI", "gemini-3.5-flash")}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=PROVIDERS, default="claude")
    ap.add_argument("--prompt", choices=PROMPTS, nargs="+", default=PROMPTS)
    ap.add_argument("--set", choices=SETS, nargs="+", default=SETS)
    ap.add_argument("--runs", type=int, help="số lần chạy mỗi tập (mặc định dev 1, holdout 3)")
    ap.add_argument("--resume", action="store_true", help="bỏ qua lượt đã có output")
    args = ap.parse_args()

    load_env(ROOT / ".env")
    load_env(ROOT.parent / "P01-ac-extraction" / ".env", only_keys=True)
    call, name, default_model = PROVIDERS[args.provider]
    key, model = os.environ.get(f"{name}_API_KEY"), os.environ.get(f"{name}_MODEL", default_model)
    if not key and args.provider != "claude-code":
        sys.exit(f"Thiếu {name}_API_KEY: điền vào file .env cạnh run.py, hoặc đặt biến môi trường")

    out_dir = ROOT / "outputs" / args.provider
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "run.log", "a", encoding="utf-8") as log:
        for prompt in args.prompt:
            system = (ROOT / f"prompt-{prompt}.md").read_text(encoding="utf-8")
            for part in args.set:
                user = user_message(read_cases(part))
                for run in range(1, (args.runs or RUNS[part]) + 1):
                    out = out_dir / f"{prompt}-{part}-{run}.jsonl"
                    if args.resume and out.exists():
                        continue
                    start = time.time()
                    text, stop, tin, tout, served = call(key, model, system, user)
                    out.write_text(text, encoding="utf-8")
                    line = (f"{time.strftime('%Y-%m-%d %H:%M:%S')} {out.stem} provider={args.provider} model={model} trả_lời={served} "
                            f"stop={stop} in={tin} out={tout} {time.time() - start:.1f}s")
                    print(line)
                    log.write(line + "\n")
                    log.flush()
    print(f"Xong. Kiểm tra: python validate.py outputs/{args.provider}/")


if __name__ == "__main__":
    main()
