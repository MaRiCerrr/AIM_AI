"""Gọi Gemini (Interactions API) cho bài O02. Không bao giờ ghi API key ra log."""
from __future__ import annotations

import http.client
import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ENV = Path(__file__).parent.parent / "P01-ac-extraction" / ".env"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
TEMPORARY = (429, 500, 502, 503, 504, 529)
GAP_SECONDS = 4.5
CALL_SECONDS = 60

_rate_lock = threading.Lock()
_last_call = -GAP_SECONDS


class ModelError(Exception):
    def __init__(self, message: str, status_code: int | None = None, retry_after_s: float | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.retry_after_s = retry_after_s


def api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    raise ModelError("Không có GEMINI_API_KEY", status_code=401)


def extract_usage(response: dict) -> dict[str, int]:
    usage = response.get("usage") or {}
    in_tok = int(usage.get("total_input_tokens") or usage.get("input_tokens") or 0)
    out_tok = int(usage.get("total_output_tokens") or usage.get("output_tokens") or 0)
    total_tok = int(usage.get("total_tokens") or (in_tok + out_tok))
    return {"input_tokens": in_tok, "output_tokens": out_tok, "total_tokens": total_tok}


def extract_text(response: dict) -> str:
    parts: list[str] = []
    for step in response.get("steps") or []:
        if isinstance(step, dict) and step.get("type") == "model_output":
            for c in step.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "text" and c.get("text"):
                    parts.append(str(c["text"]))
    if parts:
        return "\n".join(parts).strip()
    for item in response.get("outputs") or []:
        if isinstance(item, dict) and item.get("type") == "text" and item.get("text"):
            parts.append(str(item["text"]))
    return "\n".join(parts).strip()


def parse_json_object(raw_text: str) -> dict:
    text = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Phản hồi JSON không phải object")
    return data


def call_model(system: str, prompt: str, output_tokens: int = 500, timeout: float = CALL_SECONDS) -> dict:
    """Gọi 1 lượt duy nhất (retry do resilience.py quản lý theo retry ownership)."""
    global _last_call
    payload = {
        "model": MODEL,
        "store": False,
        "system_instruction": system,
        "input": [{"type": "user_input", "content": [{"type": "text", "text": prompt}]}],
        "generation_config": {"max_output_tokens": output_tokens},
    }
    body = json.dumps(payload).encode("utf-8")
    with _rate_lock:
        sleep_for = max(0.0, _last_call + GAP_SECONDS - time.monotonic())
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
            data["_latency_s"] = round(time.monotonic() - t0, 2)
            return data
    except urllib.error.HTTPError as e:
        ra = e.headers.get("retry-after") or ""
        retry_after = float(ra) if ra.replace(".", "", 1).isdigit() else None
        msg = f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}"
        raise ModelError(msg, status_code=e.code, retry_after_s=retry_after) from None
    except (TimeoutError, urllib.error.URLError) as e:
        raise ModelError(f"Timeout/Network: {e}", status_code=504) from None
    except (OSError, http.client.HTTPException, ValueError) as e:
        raise ModelError(f"Connection error: {e}", status_code=503) from None
