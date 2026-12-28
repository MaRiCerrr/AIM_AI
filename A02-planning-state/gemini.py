"""Gọi Gemini, giống bài A01 nhưng nhận danh sách tool cho từng lần gọi.

Key đọc từ biến môi trường GEMINI_API_KEY, hoặc từ ../P01-ac-extraction/.env."""
import http.client
import json
import os
import random
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ENV = Path(__file__).parent.parent / "P01-ac-extraction" / ".env"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
TEMPORARY = (429, 500, 502, 503, 504, 529)
MAX_RETRIES = 3
MAX_OUTPUT = 4096    # số token dài nhất của một câu trả lời
CALL_SECONDS = 120  # một lần gọi im lặng lâu hơn thì coi như API bị treo và gọi lại
MAX_WAIT = 120      # API bắt chờ lâu hơn (thường là hết quota) thì dừng ngay
STOP_REASONS = {"requires_action": "tool_use", "completed": "end_turn", "incomplete": "max_tokens"}


class ModelError(Exception):
    """API lỗi sau khi đã thử lại, hoặc lỗi không nên thử lại."""


@dataclass
class Reply:
    stop_reason: str
    steps: list
    calls: list = field(default_factory=list)  # [{"id", "name", "arguments"}]
    text: str = ""
    tokens: int = 0


def api_key():
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    return None


def to_reply(data):
    steps, status = data.get("steps") or [], data.get("status", "không có status")
    return Reply(
        stop_reason=STOP_REASONS.get(status, status), steps=steps,
        calls=[{"id": s.get("id"), "name": s.get("name"), "arguments": s.get("arguments") or {}}
               for s in steps if s.get("type") == "function_call"],
        text="".join(c.get("text", "") for s in steps if s.get("type") == "model_output" for c in s.get("content", [])),
        tokens=(data.get("usage") or {}).get("total_tokens", 0))


def call_model(system, steps, tools):
    """Lỗi tạm thời thì chờ lâu dần rồi gọi lại, tối đa 3 lần."""
    body = json.dumps({"model": MODEL, "store": False, "system_instruction": system, "input": steps, "tools": tools,
                       "generation_config": {"tool_choice": "validated", "max_output_tokens": MAX_OUTPUT}}).encode()
    for attempt in range(MAX_RETRIES + 1):
        request = urllib.request.Request(URL, body, {"content-type": "application/json", "x-goog-api-key": api_key()})
        wait = 5 * 2 ** attempt + random.uniform(0, 3)
        try:
            with urllib.request.urlopen(request, timeout=CALL_SECONDS) as r:
                return to_reply(json.load(r))
        except urllib.error.HTTPError as e:
            problem = f"HTTP {e.code}: {' '.join(e.read().decode('utf-8', 'replace').split())[:200]}"
            retry_after = e.headers.get("retry-after") or ""
            wait = max(wait, int(retry_after)) if retry_after.isdigit() else wait
            if e.code not in TEMPORARY or wait > MAX_WAIT:
                break
        except (OSError, http.client.HTTPException, ValueError) as e:  # quá giờ, mất kết nối, trả về không phải JSON
            problem = f"Không nhận được câu trả lời từ Gemini: {e}"
        if attempt < MAX_RETRIES:
            time.sleep(wait)
    raise ModelError(problem)
