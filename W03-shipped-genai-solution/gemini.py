"""Gọi Gemini (Interactions API) cho W03 — pinned model version, store=False, retry lỗi tạm thời."""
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

from config import PINNED_MODEL_VERSION

ENV = Path(__file__).parent.parent / "P01-ac-extraction" / ".env"
URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = PINNED_MODEL_VERSION
TEMPORARY_HTTP_CODES = (429, 500, 502, 503, 504, 529)
MAX_RETRIES = 3
GAP_SECONDS = float(os.environ.get("GEMINI_GAP_SECONDS") or "4.5")
CALL_SECONDS = 60.0

MODEL_PRICING_USD_PER_1M: dict[str, tuple[float, float, float]] = {
    # Giá paid tier Standard, đối chiếu ngày 2026-12-31:
    # https://cloud.google.com/gemini-enterprise-agent-platform/generative-ai/pricing
    "gemini-3.5-flash-lite": (0.30, 2.50, 0.03),
    "gemini-2.5-flash-lite": (0.10, 0.40, 0.01),
}
DEFAULT_PRICING_USD_PER_1M = (0.30, 2.50, 0.03)

_rate_lock = threading.Lock()
_last_call = -GAP_SECONDS


def get_pricing_info(model: str | None = None) -> dict[str, float | str]:
    target = model or MODEL
    env_in = os.environ.get("GEMINI_INPUT_PRICE_PER_1M")
    env_out = os.environ.get("GEMINI_OUTPUT_PRICE_PER_1M")
    env_cached = os.environ.get("GEMINI_CACHED_PRICE_PER_1M")
    if env_in and env_out:
        return {
            "model": target,
            "input_usd_per_1m": float(env_in),
            "output_usd_per_1m": float(env_out),
            "cached_usd_per_1m": float(env_cached) if env_cached else round(float(env_in) * 0.25, 4),
            "pricing_source": "env_override",
        }
    if target in MODEL_PRICING_USD_PER_1M:
        i, o, c = MODEL_PRICING_USD_PER_1M[target]
        return {
            "model": target,
            "input_usd_per_1m": i,
            "output_usd_per_1m": o,
            "cached_usd_per_1m": c,
            "pricing_source": "reference_table",
        }
    i, o, c = DEFAULT_PRICING_USD_PER_1M
    return {
        "model": target,
        "input_usd_per_1m": i,
        "output_usd_per_1m": o,
        "cached_usd_per_1m": c,
        "pricing_source": "fallback_default",
    }


class ModelError(Exception):
    """Lỗi gọi model kèm phân loại tạm thời vs vĩnh viễn cho retry/DLQ."""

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


def estimate_cost_usd(
    input_tokens: int,
    output_tokens: int,
    cached_tokens: int = 0,
    model: str | None = None,
) -> float:
    p = get_pricing_info(model)
    billable_input = max(0, input_tokens - cached_tokens)
    cost = (
        billable_input * float(p["input_usd_per_1m"])
        + cached_tokens * float(p["cached_usd_per_1m"])
        + output_tokens * float(p["output_usd_per_1m"])
    ) / 1_000_000
    return round(cost, 6)


def extract_usage(response: dict, model: str | None = None) -> dict[str, int | float]:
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
        "cost_usd": estimate_cost_usd(in_tok, out_tok, cached_tok, model=model),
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
    target_model = model or MODEL
    payload = {
        "model": target_model,
        "store": False,  # Data residency: không lưu trữ prompt/output phía provider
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
                api_s = round(time.monotonic() - t0, 2)
                data["_api_latency_s"] = api_s
                data["_wait_s"] = round(sleep_for, 2)
                data["_latency_s"] = api_s
                data["_attempts"] = attempts
                data["_model_version"] = target_model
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
