"""Gọi Gemini (Interactions API), giống gemini.py của bài A03 nhưng gọn hơn và giữ nguyên bảng usage để đo token từng lượt.

Key đọc từ biến môi trường GEMINI_API_KEY, hoặc từ ../P01-ac-extraction/.env. Không bao giờ ghi key ra log.
"""
import http.client
import json
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

ENV = Path(__file__).parent.parent / "P01-ac-extraction" / ".env"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
TEMPORARY = (429, 500, 502, 503, 504, 529)
MAX_RETRIES = 3
GAP_SECONDS = 4.5  # dưới 15 lần mỗi phút của gói miễn phí
CALL_SECONDS = 120

last_call = -GAP_SECONDS


class ModelError(Exception):
    pass


def api_key():
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    raise ModelError("Không có GEMINI_API_KEY")


def call_model(system, steps, tools, output_tokens=2048):
    """Trả về dict: steps, status, usage (nguyên văn từ API)."""
    global last_call
    body = json.dumps({"model": MODEL, "store": False, "system_instruction": system, "input": steps, "tools": tools,
                       "generation_config": {"tool_choice": "validated", "max_output_tokens": output_tokens}}).encode()
    problems = []
    for attempt in range(MAX_RETRIES + 1):
        wait = 5 * 2 ** attempt + random.uniform(0, 3)
        time.sleep(max(0, last_call + GAP_SECONDS - time.monotonic()))
        last_call = time.monotonic()
        request = urllib.request.Request(URL, body, {"content-type": "application/json", "x-goog-api-key": api_key()})
        try:
            with urllib.request.urlopen(request, timeout=CALL_SECONDS) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            problem = f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}"
            if e.code not in TEMPORARY:
                raise ModelError(problem) from None
            retry_after = e.headers.get("retry-after") or ""
            if retry_after.isdigit():
                wait = max(wait, int(retry_after))
        except (OSError, http.client.HTTPException, ValueError) as e:
            problem = f"Không nhận được câu trả lời: {e}"
        problems.append(problem)
        if attempt == MAX_RETRIES:
            break
        time.sleep(wait)
    raise ModelError(" | ".join(problems))


if __name__ == "__main__":
    data = call_model("Trả lời ngắn.", [{"type": "user_input", "content": [{"type": "text", "text": "Nói xin chào"}]}], [], 100)
    print(json.dumps({"status": data.get("status"), "usage": data.get("usage"), "steps": data.get("steps")}, ensure_ascii=False, indent=1))
