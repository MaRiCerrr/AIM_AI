"""Gọi Gemini (Interactions API) cho W01 — hỗ trợ retry chính sách M7 và trích cached tokens.

Key đọc từ biến môi trường GEMINI_API_KEY, hoặc từ ../P01-ac-extraction/.env.
Không bao giờ ghi API key ra log.
"""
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
TEMPORARY_HTTP_CODES = (429, 500, 502, 503, 504, 529)
MAX_RETRIES = 3
GAP_SECONDS = 4.5
CALL_SECONDS = 60.0

_rate_lock = threading.Lock()
_last_call = -GAP_SECONDS


class ModelError(Exception):
    """Lỗi gọi model kèm phân loại tạm thời vs vĩnh viễn để áp dụng chính sách retry/DLQ."""

    def __init__(self, message: str, *, transient: bool = False, status_code: int | None = None) -> None:
        super().__init__(message)
        self.transient = transient
        self.status_code = status_code


def api_key() -> str:
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"]
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    raise ModelError("Không có GEMINI_API_KEY", transient=False)


def extract_usage(response: dict) -> dict[str, int]:
    usage = response.get("usage") or {}
    in_tok = int(usage.get("total_input_tokens") or usage.get("input_tokens") or 0)
    out_tok = int(usage.get("total_output_tokens") or usage.get("output_tokens") or 0)
    cached_tok = int(usage.get("total_cached_tokens") or usage.get("cached_tokens") or 0)
    total_tok = int(usage.get("total_tokens") or (in_tok + out_tok))
    return {
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cached_tokens": cached_tok,
        "total_tokens": total_tok,
    }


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
    if parts:
        return "\n".join(parts).strip()
    if isinstance(response.get("text"), str):
        return response["text"].strip()
    return ""


def parse_json_object(raw_text: str) -> dict:
    """Trích JSON object từ phản hồi model (chịu được markdown code fence)."""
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


def call_model(
    system: str,
    prompt: str,
    output_tokens: int = 1200,
    model: str | None = None,
    timeout: float = CALL_SECONDS,
    max_retries: int = MAX_RETRIES,
) -> dict:
    """Gọi model. `timeout` là TỔNG ngân sách thời gian (chờ nhịp gọi + mọi lần thử + backoff),
    mỗi lần thử không quá CALL_SECONDS. Hết ngân sách thì dừng, không retry thêm."""
    global _last_call
    deadline = time.monotonic() + timeout
    payload = {
        "model": model or MODEL,
        "store": False,
        "system_instruction": system,
        "input": [{"type": "user_input", "content": [{"type": "text", "text": prompt}]}],
        "generation_config": {"max_output_tokens": output_tokens},
    }
    body = json.dumps(payload).encode("utf-8")
    problems: list[str] = []
    attempts = 0
    for attempt in range(max_retries + 1):
        attempts = attempt + 1
        wait = 4 * (2**attempt) + random.uniform(0, 2)
        with _rate_lock:
            sleep_for = max(0.0, _last_call + GAP_SECONDS - time.monotonic())
            if time.monotonic() + sleep_for >= deadline:
                problems.append(f"Hết ngân sách thời gian {timeout:.1f}s")
                raise ModelError(" | ".join(problems), transient=True)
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
            with urllib.request.urlopen(request, timeout=max(0.1, min(CALL_SECONDS, deadline - time.monotonic()))) as r:
                data = json.load(r)
                data["_latency_s"] = round(time.monotonic() - t0, 2)
                data["_attempts"] = attempts
                return data
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", "replace")[:300]
            problem = f"HTTP {e.code}: {err_body}"
            if e.code not in TEMPORARY_HTTP_CODES:
                raise ModelError(problem, transient=False, status_code=e.code) from None
            retry_after = e.headers.get("retry-after") or ""
            if retry_after.isdigit():
                wait = max(wait, float(retry_after))
        except (OSError, http.client.HTTPException, ValueError) as e:
            problem = f"Lỗi kết nối/đọc JSON: {e}"
        problems.append(problem)
        if attempt == max_retries:
            break
        if time.monotonic() + wait >= deadline:
            problems.append(f"Hết ngân sách thời gian {timeout:.1f}s, không thử lại")
            break
        time.sleep(wait)
    raise ModelError(" | ".join(problems), transient=True)
