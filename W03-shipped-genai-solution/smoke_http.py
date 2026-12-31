"""Kiểm tra dịch vụ ĐANG CHẠY qua HTTP (cục bộ, Docker hoặc URL đã deploy) và ghi bằng chứng ra log-http.md.

Dùng: W03_ADMIN_TOKEN=... python -B smoke_http.py http://127.0.0.1:8080

Lưu ý: script bật rồi tắt kill switch, rollback rồi trả lại release ban đầu trên chính dịch vụ đó.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def call(base: str, method: str, path: str, body: dict | None = None, token: str = "") -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Admin-Token"] = token
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def run_smoke(base: str, token: str, release_id: str = "v2.4.1") -> list[dict]:
    steps: list[dict] = []

    def step(name: str, expected: tuple[int, ...], got: tuple[int, dict], keys: tuple[str, ...]) -> dict:
        code, payload = got
        steps.append(
            {"step": name, "http": code, "ok": code in expected, "detail": {k: payload.get(k) for k in keys if k in payload}}
        )
        return payload

    health = step("GET /health", (200,), call(base, "GET", "/health"), ("status", "active_release", "kill_switch", "pinned_model_version"))
    original = health["active_release"]
    was_killed = bool(health["kill_switch"])
    if was_killed:
        raise SystemExit("Kill switch đang bật trên dịch vụ này, không chạy smoke để tránh tắt nhầm.")
    gen_keys = ("status", "trace_id", "model_version", "replayed_from_cache", "latency_s", "error")
    gen = step("POST /generate", (200,), call(base, "POST", "/generate", {"release_id": release_id}), gen_keys)
    step("POST /feedback (góp ý không có rating)", (400,), call(base, "POST", "/feedback", {"trace_id": gen.get("trace_id")}), ("error",))
    step("POST /admin/kill-switch không token", (401, 503), call(base, "POST", "/admin/kill-switch", {"enabled": True}), ("error",))
    try:
        step("Bật kill switch", (200,), call(base, "POST", "/admin/kill-switch", {"enabled": True, "reason": "smoke test"}, token), ("kill_switch", "error"))
        step("POST /generate khi kill switch bật", (503,), call(base, "POST", "/generate", {"release_id": release_id}), ("status",))
    finally:
        step("Tắt kill switch", (200,), call(base, "POST", "/admin/kill-switch", {"enabled": False}, token), ("kill_switch", "error"))
    try:
        step("Rollback về v0.9.0-baseline", (200,), call(base, "POST", "/admin/rollback", {"target_release": "v0.9.0-baseline"}, token), ("active_release", "error"))
        step("POST /generate sau rollback", (200,), call(base, "POST", "/generate", {"release_id": release_id}), gen_keys)
    finally:
        step("Trả lại release ban đầu", (200,), call(base, "POST", "/admin/rollback", {"target_release": original}, token), ("active_release", "error"))
    step("GET /metrics", (200,), call(base, "GET", "/metrics"), ("availability_pct", "latency_p95_s", "avg_cost_usd", "error_rate", "alerts"))
    return steps


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080").rstrip("/")
    steps = run_smoke(base, os.environ.get("W03_ADMIN_TOKEN") or "")
    lines = [
        "# Log smoke test qua HTTP — W03",
        "",
        f"- **Dịch vụ:** {base}",
        f"- **Thời điểm (UTC):** {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"- **Kết quả:** {sum(s['ok'] for s in steps)}/{len(steps)} bước đúng kỳ vọng",
        "",
        "| Bước | HTTP | Kết quả | Chi tiết |",
        "|---|---:|---|---|",
    ]
    for s in steps:
        detail = json.dumps(s["detail"], ensure_ascii=False).replace("|", "\\|")
        lines.append(f"| {s['step']} | {s['http']} | {'OK' if s['ok'] else 'SAI'} | `{detail}` |")
    text = "\n".join(lines) + "\n"
    (Path(__file__).parent / "log-http.md").write_text(text, encoding="utf-8")
    print(text)
    return 0 if all(s["ok"] for s in steps) else 1


if __name__ == "__main__":
    sys.exit(main())
