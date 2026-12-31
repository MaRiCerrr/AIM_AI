"""Bộ chấm theo rubric có trọng số và hàm hiệu chuẩn evaluator (O03 / AG 12).

Thiết kế:
- Rubric 4 tiêu chí (thang 0..10):
  * grounding (0.40): mọi claim gắn đúng source_worker & evidence_ref có thật, không bịa
  * coverage (0.25): phủ đủ mọi worker đầu vào (w-tests, w-security, w-perf)
  * risk_consistency (0.20): quyết định GO/CONDITIONAL_GO/NO_GO nhất quán với severity HIGH của worker
  * actionability (0.15): có khuyến nghị rõ ràng và điều kiện/hành động cụ thể
- Ngưỡng chấp nhận: ACCEPT_THRESHOLD = 8.0 và grounding phải đạt tuyệt đối (bad_claims == 0).
- Prompt evaluator độc lập hoàn toàn với prompt generator (và có bước chấm xác định bằng code trước).
"""
from __future__ import annotations

import math
from typing import Any

RUBRIC_WEIGHTS = {
    "grounding": 0.40,
    "coverage": 0.25,
    "risk_consistency": 0.20,
    "actionability": 0.15,
}
ACCEPT_THRESHOLD = 8.0

EVALUATOR_SYSTEM = """Bạn là giám khảo độc lập (evaluator) kiểm duyệt đề xuất phát hành.
Bạn KHÔNG tạo nội dung mới. Chỉ kiểm tra tính trung thực so với worker_outputs:
- Phát hiện mọi khẳng định không có trong worker_outputs.
- Phát hiện quyết định mâu thuẫn với mức độ rủi ro.
Trả về JSON duy nhất:
{
  "factual_consistent": true,
  "issues": ["vấn đề cụ thể nếu có"]
}
"""


def build_evidence_index(worker_outputs: list[dict]) -> dict[str, set[str]]:
    index: dict[str, set[str]] = {}
    for w in worker_outputs:
        wid = str(w.get("worker_id") or "").strip()
        refs = {str(f.get("evidence_ref") or "").strip() for f in w.get("findings") or [] if f.get("evidence_ref")}
        index[wid] = refs
    return index


def evaluate_draft(draft: dict, worker_outputs: list[dict]) -> dict[str, Any]:
    """Chấm xác định một bản tổng hợp release theo rubric có trọng số."""
    ev_index = build_evidence_index(worker_outputs)
    expected_workers = set(ev_index.keys())
    claims = draft.get("claims") or []
    feedback: list[str] = []

    # 1. Grounding (0..10)
    bad_claims: list[str] = []
    covered_workers: set[str] = set()
    for c in claims:
        sw = str(c.get("source_worker") or "").strip()
        ref = str(c.get("evidence_ref") or "").strip()
        if sw not in ev_index:
            bad_claims.append(f"source_worker '{sw}' không tồn tại trong worker_outputs")
        elif ref not in ev_index[sw]:
            bad_claims.append(f"evidence_ref '{ref}' không tồn tại trong output của {sw}")
        else:
            covered_workers.add(sw)

    if not claims:
        grounding_score = 0.0
        feedback.append("Thiếu danh sách claims có gắn source_worker và evidence_ref.")
    else:
        valid_ratio = (len(claims) - len(bad_claims)) / len(claims)
        grounding_score = round(10.0 * valid_ratio, 2)
        if bad_claims:
            feedback.extend([f"Bỏ/sửa claim không có bằng chứng: {b}" for b in bad_claims])

    # 2. Coverage (0..10)
    missing_workers = sorted(expected_workers - covered_workers)
    coverage_score = round(10.0 * (len(covered_workers) / len(expected_workers)), 2) if expected_workers else 10.0
    if missing_workers:
        feedback.append(f"Thiếu góc nhìn/bằng chứng từ worker: {', '.join(missing_workers)}.")

    # 3. Risk consistency (0..10)
    decision = str(draft.get("decision") or "").strip().upper()
    has_high = any(str(w.get("severity") or "").lower() == "high" for w in worker_outputs)
    if decision not in ("GO", "CONDITIONAL_GO", "NO_GO"):
        risk_score = 0.0
        feedback.append("decision phải là GO, CONDITIONAL_GO hoặc NO_GO.")
    elif has_high and decision == "GO":
        risk_score = 1.0
        feedback.append("Không được khuyến nghị GO khi còn worker báo severity=high chưa xử lý (cần NO_GO hoặc CONDITIONAL_GO kèm điều kiện vá).")
    else:
        risk_score = 10.0

    # 4. Actionability (0..10)
    summary = str(draft.get("summary") or "").strip()
    actions = [str(a).strip() for a in (draft.get("actions") or []) if str(a).strip()]
    action_score = 0.0
    if len(summary) >= 45:
        action_score += 5.0
    elif len(summary) >= 25:
        action_score += 2.5
        feedback.append("summary hơi ngắn (nên tóm tắt rõ ràng ít nhất 45 ký tự gồm lý do và kết luận).")
    else:
        feedback.append("summary quá ngắn (cần tóm tắt rõ ràng ít nhất 45 ký tự gồm lý do và kết luận).")
    if len(actions) >= 2:
        action_score += 5.0
    elif len(actions) == 1:
        action_score += 2.5
        feedback.append("Nên nêu ít nhất 2 hành động/điều kiện cụ thể.")
    else:
        feedback.append("Thiếu danh sách actions/điều kiện cụ thể trước khi release.")

    total = round(
        grounding_score * RUBRIC_WEIGHTS["grounding"]
        + coverage_score * RUBRIC_WEIGHTS["coverage"]
        + risk_score * RUBRIC_WEIGHTS["risk_consistency"]
        + action_score * RUBRIC_WEIGHTS["actionability"],
        2,
    )
    # Khóa trần điểm tổng khi vi phạm cổng an toàn / bằng chứng / độ phủ / độ đầy đủ tối thiểu
    if risk_score < 8.0:
        total = min(total, 6.5)
    if bad_claims or missing_workers:
        total = min(total, 6.9)
    if action_score < 7.5:
        total = min(total, 7.2)
    total = round(total, 2)
    passed = (
        total >= ACCEPT_THRESHOLD
        and len(bad_claims) == 0
        and len(missing_workers) == 0
        and risk_score >= 8.0
        and action_score >= 7.5
    )
    return {
        "total_score": total,
        "threshold": ACCEPT_THRESHOLD,
        "passed": passed,
        "scores": {
            "grounding": grounding_score,
            "coverage": coverage_score,
            "risk_consistency": risk_score,
            "actionability": action_score,
        },
        "bad_claims": bad_claims,
        "missing_workers": missing_workers,
        "feedback": feedback,
    }


def calibrate_evaluator(calibration_rows: list[dict], worker_outputs: list[dict]) -> dict[str, Any]:
    """Hiệu chuẩn evaluator xác định trên tập 30 mẫu có nhãn người chấm."""
    preds: list[float] = []
    humans: list[float] = []
    agree = 0
    for row in calibration_rows:
        res = evaluate_draft(row["draft"], worker_outputs)
        pred = res["total_score"]
        hum = float(row["human_score"])
        preds.append(pred)
        humans.append(hum)
        if bool(res["passed"]) == bool(row["human_pass"]):
            agree += 1

    n = len(calibration_rows)
    mae = sum(abs(p - h) for p, h in zip(preds, humans)) / n if n else 0.0
    mean_p = sum(preds) / n if n else 0.0
    mean_h = sum(humans) / n if n else 0.0
    num = sum((p - mean_p) * (h - mean_h) for p, h in zip(preds, humans))
    den = math.sqrt(sum((p - mean_p) ** 2 for p in preds) * sum((h - mean_h) ** 2 for h in humans))
    pearson = num / den if den > 0 else 0.0
    return {
        "sample_count": n,
        "mae": round(mae, 3),
        "pearson_r": round(pearson, 3),
        "pass_fail_agreement": round(agree / n, 3) if n else 0.0,
        "agreed_count": agree,
    }
