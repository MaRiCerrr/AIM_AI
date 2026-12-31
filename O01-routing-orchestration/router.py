"""Simple Routing baseline (thử trước khi dùng orchestrator-workers).

Router chọn DUY NHẤT 1 subsystem theo đường dẫn đã biết, rồi chạy đúng 1 worker cho subsystem đó.
Thiết kế này rẻ và nhanh cho sự cố đơn hệ thống (INC-01, INC-02), nhưng sẽ thiếu bằng chứng
với sự cố dây chuyền hoặc mơ hồ trên nhiều hệ thống (INC-03, INC-04).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable

from gemini import call_model, extract_text, extract_usage, parse_json_object

ALLOWED_SUBSYSTEMS = ("auth", "payments", "database", "gateway")
SUBSYSTEM_DIR = Path(__file__).parent / "subsystems"

ROUTER_SYSTEM = """Bạn là router phân loại sự cố đơn giản.
Nhiệm vụ: đọc mô tả sự cố và chọn DUY NHẤT MỘT hệ thống con phù hợp nhất trong:
- auth: đăng nhập, SSO, SAML, 401, session, token
- payments: checkout, thanh toán, billing, Stripe webhook, duplicate charge, pending order
- database: Postgres, lock, connection pool, migration, slow query, replica
- gateway: HTTP 502, 504, timeout biên, circuit breaker, routing edge

Trả về JSON duy nhất:
{
  "subsystem": "auth | payments | database | gateway",
  "confidence": 0.0,
  "reason": "lý do ngắn gọn"
}
"""

WORKER_SYSTEM = """Bạn là kỹ sư trực cho MỘT hệ thống con duy nhất.
Chỉ được dựa vào dữ liệu log/metrics của hệ thống con được cung cấp. KHÔNG suy đoán hệ thống khác.
Trả về JSON duy nhất:
{
  "subsystem": "<tên>",
  "severity": "critical | degraded | healthy",
  "summary": "tóm tắt tối đa 2 câu",
  "findings": [
    {"claim": "khẳng định cụ thể có số liệu", "evidence_ref": "MÃ_EVENT (vd AUTH-02)"}
  ]
}
"""


def load_subsystem_data(subsystem: str, data_dir: Path = SUBSYSTEM_DIR) -> dict:
    if subsystem not in ALLOWED_SUBSYSTEMS:
        raise ValueError(f"Subsystem không hợp lệ: {subsystem}")
    path = data_dir / f"{subsystem}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def rule_route(incident: dict) -> dict:
    """Router deterministic rẻ nhất (0 token LLM) để làm mốc kiểm thử offline."""
    text = f"{incident.get('title', '')} {incident.get('description', '')}".lower()
    keywords = {
        "auth": ("sso", "401", "đăng nhập", "login", "saml", "token"),
        "payments": ("duplicate charge", "billing", "webhook", "checkout", "thanh toán", "pending"),
        "database": ("postgres", "db-primary", "migration", "lock", "connection pool"),
        "gateway": ("504", "502", "gateway", "circuit breaker"),
    }
    best_sub = "gateway"
    best_score = 0
    for sub, words in keywords.items():
        score = sum(1 for w in words if w in text)
        if score > best_score:
            best_score = score
            best_sub = sub
    return {
        "subsystem": best_sub,
        "confidence": round(min(0.95, 0.35 + 0.25 * best_score), 2) if best_score else 0.25,
        "reason": f"Khớp {best_score} từ khóa thuộc {best_sub}" if best_score else "Không có từ khóa rõ, fallback về gateway",
    }


def run_simple_routing(
    incident: dict,
    model_fn: Callable[..., dict] | None = None,
    worker_fn: Callable[[str, str, dict], dict] | None = None,
    data_dir: Path = SUBSYSTEM_DIR,
) -> dict:
    """Chạy Simple Routing baseline: 1 bước route + 1 worker duy nhất."""
    t0 = time.monotonic()
    llm = model_fn or call_model
    total_tokens = 0
    route_tokens = 0

    if model_fn is None and worker_fn is not None:
        # Chế độ test offline nhanh nếu chỉ truyền worker_fn
        decision = rule_route(incident)
    else:
        prompt = f"Sự cố {incident['id']}: {incident['title']}\nMô tả: {incident['description']}"
        resp = llm(ROUTER_SYSTEM, prompt, output_tokens=300)
        usage = extract_usage(resp)
        route_tokens = usage["total_tokens"]
        total_tokens += route_tokens
        parsed = parse_json_object(extract_text(resp))
        sub = str(parsed.get("subsystem") or "").strip().lower()
        if sub not in ALLOWED_SUBSYSTEMS:
            sub = rule_route(incident)["subsystem"]
        decision = {
            "subsystem": sub,
            "confidence": float(parsed.get("confidence") or 0.5),
            "reason": str(parsed.get("reason") or ""),
        }

    chosen = decision["subsystem"]
    sub_data = load_subsystem_data(chosen, data_dir=data_dir)
    if worker_fn is not None:
        worker_out = worker_fn(chosen, incident["description"], sub_data)
    else:
        prompt = (
            f"Sự cố {incident['id']}: {incident['title']}\n"
            f"Mô tả: {incident['description']}\n"
            f"Dữ liệu CHỈ của hệ thống {chosen}:\n{json.dumps(sub_data, ensure_ascii=False, indent=2)}"
        )
        w_resp = llm(WORKER_SYSTEM, prompt, output_tokens=600)
        w_usage = extract_usage(w_resp)
        w_parsed = parse_json_object(extract_text(w_resp))
        worker_out = {
            "worker_id": f"route-w1-{chosen}",
            "subsystem": chosen,
            "status": "ok",
            "severity": w_parsed.get("severity", "unknown"),
            "summary": w_parsed.get("summary", ""),
            "findings": w_parsed.get("findings") or [],
            "tokens": w_usage["total_tokens"],
            "latency_s": w_resp.get("_latency_s", 0.0),
            "error": None,
        }

    total_tokens += int(worker_out.get("tokens") or 0)
    elapsed = round(time.monotonic() - t0, 2)
    return {
        "incident_id": incident["id"],
        "pattern": "simple_routing",
        "route_decision": decision,
        "investigated_subsystems": [chosen],
        "workers_spawned": 1,
        "worker_results": [worker_out],
        "summary": worker_out.get("summary", ""),
        "evidence_ids": [f.get("evidence_ref", "") for f in worker_out.get("findings", []) if f.get("evidence_ref")],
        "tokens": {
            "router": route_tokens,
            "workers": int(worker_out.get("tokens") or 0),
            "total": total_tokens,
        },
        "latency_s": elapsed,
    }
