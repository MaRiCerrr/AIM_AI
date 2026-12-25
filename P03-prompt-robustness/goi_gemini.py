"""Chạy prompt v3 qua Gemini API, gửi kèm schema.json để API ép output đúng khuôn. Không cần thư viện ngoài.

Chạy: python goi_gemini.py            chạy 26 ca, ca nào có output rồi thì bỏ qua
      python goi_gemini.py D01 H11    chỉ chạy các ca này
Key đọc từ biến môi trường GEMINI_API_KEY, hoặc từ ../P01-ac-extraction/.env.

Schema chỉ ép được hình dạng JSON. Trích dẫn, email được phép và dữ liệu riêng tư vẫn do validator.py kiểm.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

from goi_model import ROOT, load_template, render, send
from validator import read_cases, run

OUT = ROOT / "output-gemini.json"
ENV = ROOT.parent / "P01-ac-extraction" / ".env"
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
SCHEMA = json.loads((ROOT / "schema.json").read_text(encoding="utf-8"))


def setting(name, default=None):
    if os.environ.get(name):
        return os.environ[name]
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == name and value.strip():
                return value.strip().strip("\"'")
    return default


KEY = setting("GEMINI_API_KEY")
MODEL = setting("GEMINI_MODEL", "gemini-3.5-flash")


def call_gemini(prompt):
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0, "maxOutputTokens": 8000,
                                 "responseFormat": {"text": {"mimeType": "APPLICATION_JSON", "schema": SCHEMA}}}}
    for attempt in range(5):
        request = urllib.request.Request(URL.format(MODEL), json.dumps(body).encode("utf-8"),
                                         {"content-type": "application/json", "x-goog-api-key": KEY})
        try:
            with urllib.request.urlopen(request, timeout=180) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            message = e.read().decode("utf-8", "replace")[:500]
            if e.code not in (429, 500, 502, 503, 504) or attempt == 4:
                raise RuntimeError(f"HTTP {e.code}: {message}") from None
            wait = min(60, 10 * 2 ** attempt)
            print(f"  HTTP {e.code}, chờ {wait} giây rồi thử lại")
            time.sleep(wait)
    parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts if not p.get("thought"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not KEY:
        sys.exit("Thiếu GEMINI_API_KEY")
    template, meta = load_template("v3")
    rows = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    done = {r["case"] for r in rows}
    cases = read_cases()
    for name in sys.argv[1:] or cases:
        if name in done:
            continue
        case, raw = cases[name], []
        prompt = render(template, {"ho_so": case["profile"], "ticket_id": name,
                                   "ticket": case["ticket"], "yeu_cau": case["request"]})

        def call_model(text):
            raw.append(send(text, meta, call_gemini, model=MODEL, case=name, schema="schema.json"))
            return raw[-1]

        result = run(prompt, case, call_model)
        rows.append({"model": MODEL, "case": name, "expected": case["expected"], "status": result["status"],
                     "errors": result["errors"], "raw": raw})
        OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(name, result["status"], f"{len(raw)} lần gọi", "; ".join(result["errors"]))
    ok = sum(r["status"] == "ok" for r in rows)
    first = sum(len(r["raw"]) == 1 for r in rows)
    print(f"{ok}/{len(rows)} ca qua validator, {first}/{len(rows)} ca đúng định dạng ngay lần gọi đầu")


if __name__ == "__main__":
    main()
