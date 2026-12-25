"""Chạy prompt P01 trên từng ticket, lưu output vào outputs/<provider>/ và log vào run.log.

Cách dùng (Python 3, không cần thư viện ngoài):
  python run.py                          # Claude, cần ANTHROPIC_API_KEY
  python run.py --provider gemini        # Gemini, cần GEMINI_API_KEY (lấy ở Google AI Studio)
  python run.py --provider gemini --list-models   # xem model Gemini key của bạn dùng được
Key và model đọc từ file .env cạnh script (hoặc biến môi trường): ANTHROPIC_API_KEY, ANTHROPIC_MODEL, GEMINI_API_KEY, GEMINI_MODEL.
Sau đó: python validate.py outputs/claude/   hoặc   python validate.py outputs/gemini/

Lưu ý Gemini gói miễn phí: Google có thể dùng input/output để cải thiện sản phẩm và người
kiểm duyệt có thể đọc — chỉ dùng ticket giả lập. Không bật JSON mode của Gemini để ràng buộc
"chỉ trả về JSON" trong prompt vẫn được kiểm tra thật."""
import argparse, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).parent


def load_env(path):
    """Đọc file .env (KEY=VALUE). Biến đã đặt sẵn trong môi trường được ưu tiên; giá trị rỗng bị bỏ qua."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if v and not os.environ.get(k):
            os.environ[k] = v


load_env(ROOT / ".env")
ap = argparse.ArgumentParser()
ap.add_argument("--provider", choices=["claude", "gemini"], default="claude")
ap.add_argument("--list-models", action="store_true", help="chỉ liệt kê model Gemini rồi thoát")
args = ap.parse_args()

if args.provider == "claude":
    KEY, MODEL = os.environ.get("ANTHROPIC_API_KEY"), os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
    key_name = "ANTHROPIC_API_KEY"
else:
    KEY, MODEL = os.environ.get("GEMINI_API_KEY"), os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
    key_name = "GEMINI_API_KEY"
if not KEY:
    sys.exit(f"Thiếu {key_name}: điền vào file .env cạnh run.py, hoặc đặt biến môi trường")

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


def http(url, body=None, headers=None, retries=4):
    """Gọi HTTP; lỗi tạm thời (429, 5xx) thì chờ rồi thử lại, lỗi khác thì dừng."""
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                                     headers={"content-type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code in (429, 500, 502, 503, 504, 529) and attempt < retries:
                wait = int(e.headers.get("retry-after") or 0) or min(60, 5 * 2 ** attempt)
                print(f"  HTTP {e.code}, chờ {wait}s rồi thử lại ({attempt + 1}/{retries})")
                time.sleep(wait)
                continue
            sys.exit(f"HTTP {e.code}: {msg}")
        except urllib.error.URLError as e:
            sys.exit(f"Không kết nối được tới {url.split('/')[2]}: {e.reason}")


if args.list_models:
    if args.provider != "gemini":
        sys.exit("--list-models chỉ dùng với --provider gemini")
    data = http(f"{GEMINI_BASE}/models?pageSize=200", headers={"x-goog-api-key": KEY})
    for m in data.get("models", []):
        if "generateContent" in m.get("supportedGenerationMethods", []):
            print(m["name"].removeprefix("models/"))
    sys.exit(0)

system = (ROOT / "prompt" / "system.md").read_text(encoding="utf-8")
template = (ROOT / "prompt" / "user_template.md").read_text(encoding="utf-8")


def call_claude(user):
    r = http("https://api.anthropic.com/v1/messages",
             {"model": MODEL, "max_tokens": 2000, "temperature": 0, "system": system,
              "messages": [{"role": "user", "content": user}]},
             {"x-api-key": KEY, "anthropic-version": "2023-06-01"})
    text = "".join(b.get("text", "") for b in r.get("content", []))
    u = r.get("usage", {})
    return text, r.get("stop_reason"), u.get("input_tokens"), u.get("output_tokens")


def call_gemini(user):
    r = http(f"{GEMINI_BASE}/models/{MODEL}:generateContent",
             {"system_instruction": {"parts": [{"text": system}]},
              "contents": [{"role": "user", "parts": [{"text": user}]}],
              "generationConfig": {"temperature": 0, "maxOutputTokens": 4000}},
             {"x-goog-api-key": KEY})
    cand = (r.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []) if not p.get("thought"))
    u = r.get("usageMetadata", {})
    return text, cand.get("finishReason"), u.get("promptTokenCount"), u.get("candidatesTokenCount")


call = call_claude if args.provider == "claude" else call_gemini
out_dir = ROOT / "outputs" / args.provider
out_dir.mkdir(parents=True, exist_ok=True)
with open(ROOT / "run.log", "a", encoding="utf-8") as log:
    for t in sorted((ROOT / "tickets").glob("*.md")):
        user = template.replace("{ticket_id}", t.stem).replace("{ticket_text}", t.read_text(encoding="utf-8").strip())
        start = time.time()
        text, stop, tin, tout = call(user)
        (out_dir / f"{t.stem}.json").write_text(text, encoding="utf-8")
        line = (f"{time.strftime('%Y-%m-%d %H:%M:%S')} {t.stem} provider={args.provider} model={MODEL} "
                f"stop={stop} in={tin} out={tout} {time.time() - start:.1f}s")
        print(line)
        log.write(line + "\n")
print(f"Xong. Kiểm tra: python validate.py outputs/{args.provider}/")
