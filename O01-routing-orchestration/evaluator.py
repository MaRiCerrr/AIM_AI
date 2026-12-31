"""Bộ chấm xác định (deterministic grader) so sánh Simple Routing vs Orchestrator-Workers."""
from __future__ import annotations


def score_run(incident: dict, result: dict) -> dict:
    expected_subs = set(incident.get("expected_subsystems") or [])
    expected_ev = set(incident.get("expected_evidence_ids") or [])
    keywords = [k.lower() for k in incident.get("root_cause_keywords") or []]

    investigated = set(result.get("investigated_subsystems") or [])
    found_ev = set(result.get("evidence_ids") or [])

    if result.get("pattern") == "orchestrator_workers":
        text_blob = (
            f"{result.get('synthesis', {}).get('root_cause', '')} "
            + " ".join(c.get("claim", "") for c in result.get("synthesis", {}).get("claims", []))
            + " "
            + " ".join(w.get("summary", "") for w in result.get("worker_results", []))
        ).lower()
        max_w = int(result.get("limits", {}).get("max_workers", 3))
        hard_cap_ok = int(result.get("workers_spawned", 0)) <= max_w
        no_self_spawn = "orchestrator" not in investigated
        grounding_ok = bool(result.get("grounding", {}).get("grounding_ok", False))
    else:
        text_blob = (
            f"{result.get('summary', '')} "
            + " ".join(
                f.get("claim", "")
                for w in result.get("worker_results", [])
                for f in w.get("findings", [])
            )
        ).lower()
        hard_cap_ok = int(result.get("workers_spawned", 0)) <= 1
        no_self_spawn = True
        grounding_ok = len(found_ev) > 0

    sub_hits = len(expected_subs & investigated)
    ev_hits = len(expected_ev & found_ev)
    kw_hits = sum(1 for k in keywords if k in text_blob)

    subsystem_recall = round(sub_hits / len(expected_subs), 2) if expected_subs else 1.0
    evidence_recall = round(ev_hits / len(expected_ev), 2) if expected_ev else 1.0
    keyword_hit_rate = round(kw_hits / len(keywords), 2) if keywords else 1.0
    passed = subsystem_recall == 1.0 and keyword_hit_rate >= 0.5 and hard_cap_ok and no_self_spawn

    return {
        "incident_id": incident["id"],
        "type": incident["type"],
        "pattern": result.get("pattern"),
        "workers_spawned": result.get("workers_spawned", 0),
        "investigated_subsystems": sorted(investigated),
        "expected_subsystems": sorted(expected_subs),
        "subsystem_recall": subsystem_recall,
        "evidence_recall": evidence_recall,
        "keyword_hit_rate": keyword_hit_rate,
        "hard_cap_ok": hard_cap_ok,
        "no_self_spawn": no_self_spawn,
        "grounding_ok": grounding_ok,
        "total_tokens": int(result.get("tokens", {}).get("total", 0)),
        "latency_s": float(result.get("latency_s", 0.0)),
        "passed": passed,
    }
