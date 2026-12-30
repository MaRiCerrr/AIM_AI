"""Gọi Gemini (Interactions API), dùng chung cách gọi ổn định từ module M4.

Key đọc từ biến môi trường GEMINI_API_KEY, hoặc từ ../P01-ac-extraction/.env. Không bao giờ ghi key ra log.
"""
import http.client
import json
import os
import random
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ENV = Path(__file__).parent.parent / "P01-ac-extraction" / ".env"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
TEMPORARY = (429, 500, 502, 503, 504, 529)
MAX_RETRIES = 3
GAP_SECONDS = 4.5
CALL_SECONDS = 120

_rate_lock = threading.Lock()
_last_call = -GAP_SECONDS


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


def extract_text(response):
    parts = []
    for step in response.get("steps") or []:
        if step.get("type") == "model_output":
            for item in step.get("content") or []:
                if item.get("text"):
                    parts.append(item["text"])
    if parts:
        return "\n".join(parts).strip()
    for item in response.get("outputs") or []:
        if item.get("type") == "text" and item.get("text"):
            parts.append(item["text"])
    return "\n".join(parts).strip()


def extract_usage(response):
    usage = response.get("usage") or {}
    in_tok = int(usage.get("total_input_tokens") or usage.get("input_tokens") or 0)
    out_tok = int(usage.get("total_output_tokens") or usage.get("output_tokens") or 0)
    total_tok = int(usage.get("total_tokens") or (in_tok + out_tok))
    return {
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "total_tokens": total_tok,
    }


def call_model(system, steps, tools=None, output_tokens=2048, model=None, timeout=CALL_SECONDS):
    global _last_call
    payload = {
        "model": model or MODEL,
        "store": False,
        "system_instruction": system,
        "input": steps,
        "generation_config": {"max_output_tokens": output_tokens},
    }
    if tools:
        payload["tools"] = tools
        payload["generation_config"]["tool_choice"] = "validated"
    body = json.dumps(payload).encode()
    problems = []
    for attempt in range(MAX_RETRIES + 1):
        wait = 5 * 2 ** attempt + random.uniform(0, 3)
        with _rate_lock:
            sleep_for = max(0, _last_call + GAP_SECONDS - time.monotonic())
            if sleep_for > 0:
                time.sleep(sleep_for)
            _last_call = time.monotonic()
        request = urllib.request.Request(
            URL,
            body,
            {"content-type": "application/json", "x-goog-api-key": api_key()},
        )
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=timeout) as r:
                data = json.load(r)
                return {
                    "text": extract_text(data),
                    "usage": extract_usage(data),
                    "latency_s": round(time.monotonic() - t0, 2),
                    "raw": data,
                }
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
