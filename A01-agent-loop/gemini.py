"""Gọi Gemini và đổi kết quả sang Reply của agent.py.

Key đọc từ biến môi trường GEMINI_API_KEY, hoặc từ ../P01-ac-extraction/.env."""
import http.client
import json
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

from agent import ModelError, Reply
from tools import DEFINITIONS

ENV = Path(__file__).parent.parent / "P01-ac-extraction" / ".env"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
TEMPORARY = (429, 500, 502, 503, 504, 529)
MAX_RETRIES = 3
CALL_SECONDS = 120  # một lần gọi im lặng lâu hơn thì coi như API bị treo và gọi lại
MAX_WAIT = 120      # API bắt chờ lâu hơn (thường là hết quota) thì báo người ngay
# Trạng thái khác (failed, cancelled...) giữ nguyên tên, agent sẽ dừng và báo người
STOP_REASONS = {"requires_action": "tool_use", "completed": "end_turn", "incomplete": "max_tokens"}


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
        stop_reason=STOP_REASONS.get(status, status), raw=status, steps=steps,
        calls=[{"id": s.get("id"), "name": s.get("name"), "arguments": s.get("arguments") or {}}
               for s in steps if s.get("type") == "function_call"],
        text="".join(c.get("text", "") for s in steps if s.get("type") == "model_output" for c in s.get("content", [])),
        tokens=(data.get("usage") or {}).get("total_tokens", 0))


def call_model(system, steps, output_tokens, seconds):
    """Lỗi tạm thời thì chờ lâu dần rồi gọi lại, tối đa 3 lần và không vượt thời gian còn lại."""
    end = time.monotonic() + seconds
    body = json.dumps({"model": MODEL, "store": False, "system_instruction": system, "input": steps, "tools": DEFINITIONS,
                       "generation_config": {"tool_choice": "validated", "max_output_tokens": output_tokens}}).encode()
    problems = []
    for attempt in range(MAX_RETRIES + 1):
        request = urllib.request.Request(URL, body, {"content-type": "application/json", "x-goog-api-key": api_key()})
        wait = 5 * 2 ** attempt + random.uniform(0, 3)
        try:
            with urllib.request.urlopen(request, timeout=max(0.1, min(CALL_SECONDS, end - time.monotonic()))) as r:
                reply = to_reply(json.load(r))
                reply.retries = problems
                return reply
        except urllib.error.HTTPError as e:
            problem = f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}"
            if e.code not in TEMPORARY:
                raise ModelError(problem) from None
            retry_after = e.headers.get("retry-after") or ""
            if retry_after.isdigit():
                if int(retry_after) > MAX_WAIT:
                    problems.append(f"{problem} (API bắt chờ {retry_after} giây nên không gọi lại)")
                    break
                wait = max(wait, int(retry_after))
        except (OSError, http.client.HTTPException, ValueError) as e:  # quá giờ, mất kết nối, trả về không phải JSON
            problem = f"Không nhận được câu trả lời từ Gemini: {e}"
        problems.append(problem)
        left = end - time.monotonic()
        if attempt == MAX_RETRIES or left <= 0:
            break
        time.sleep(min(wait, left))
    raise ModelError(" | ".join(problems))
