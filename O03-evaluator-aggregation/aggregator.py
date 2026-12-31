"""Vòng tổng hợp và tự sửa có giới hạn (evaluator-optimizer) cho bài O03.

- Giới hạn cứng MAX_ROUNDS = 3.
- Dừng sớm khi đạt ngưỡng (passed=True) hoặc khi không cải thiện so với vòng trước.
- Luôn chọn bản tốt nhất (best_draft), KHÔNG mặc định chọn bản cuối cùng.
"""
from __future__ import annotations

import json
import os
from typing import Any, Callable

from evaluator_o03 import EVALUATOR_SYSTEM, evaluate_draft
from gemini import call_model, extract_text, extract_usage, parse_json_object

MAX_ROUNDS = 3

GENERATOR_SYSTEM = """Bạn là kỹ sư tổng hợp đề xuất release (release aggregator).
Quy tắc BẮT BUỘC:
- CHỈ được dùng ý và mã evidence_ref CÓ THẬT trong worker_outputs. TUYỆT ĐỐI KHÔNG bịa mã event hay số liệu mới.
- Phải phủ đủ cả 3 worker (w-tests, w-security, w-perf).
- Nếu có worker severity=high, KHÔNG được chọn decision="GO"; hãy chọn "NO_GO" hoặc "CONDITIONAL_GO".
- Nếu có feedback từ giám khảo, phải sửa đúng từng điểm được nêu.

Trả về JSON duy nhất:
{
  "decision": "GO | CONDITIONAL_GO | NO_GO",
  "summary": "tóm tắt 1-2 câu dựa trên output của worker",
  "claims": [
    {"claim": "khẳng định lấy từ worker", "source_worker": "w-tests | w-security | w-perf", "evidence_ref": "MÃ_EVENT"}
  ],
  "actions": ["điều kiện/hành động cụ thể 1", "điều kiện/hành động cụ thể 2"]
}
"""


def run_aggregation_loop(
    worker_outputs: list[dict],
    initial_draft: dict | None = None,
    max_rounds: int = MAX_ROUNDS,
    model_fn: Callable[..., dict] | None = None,
    reviser_fn: Callable[[dict, dict, list[dict]], dict] | None = None,
    use_llm_judge: bool = False,
) -> dict[str, Any]:
    llm = model_fn or call_model
    history: list[dict[str, Any]] = []
    total_tokens = 0
    best_draft: dict | None = None
    best_eval: dict | None = None
    best_round = 0
    best_failed_draft: dict | None = None
    best_failed_eval: dict | None = None
    best_failed_round = 0
    highest_seen_score = -1.0
    stop_reason = "max_rounds"

    current_draft = initial_draft
    if current_draft is None:
        prompt = f"Hãy tổng hợp đề xuất release CHỈ từ worker_outputs sau:\n{json.dumps(worker_outputs, ensure_ascii=False, indent=2)}"
        resp = llm(GENERATOR_SYSTEM, prompt, output_tokens=800)
        total_tokens += extract_usage(resp)["total_tokens"]
        current_draft = parse_json_object(extract_text(resp))

    for round_idx in range(1, max_rounds + 1):
        ev = evaluate_draft(current_draft, worker_outputs)
        llm_judge_out = None
        if use_llm_judge and ev["passed"]:
            j_prompt = (
                f"worker_outputs:\n{json.dumps(worker_outputs, ensure_ascii=False, indent=2)}\n\n"
                f"draft:\n{json.dumps(current_draft, ensure_ascii=False, indent=2)}"
            )
            judge_model = os.environ.get("EVALUATOR_MODEL") or None
            j_kwargs: dict[str, Any] = {"output_tokens": 300}
            if judge_model is not None and model_fn is None:
                j_kwargs["model"] = judge_model
            j_resp = llm(EVALUATOR_SYSTEM, j_prompt, **j_kwargs)
            total_tokens += extract_usage(j_resp)["total_tokens"]
            llm_judge_out = parse_json_object(extract_text(j_resp))
            if not llm_judge_out.get("factual_consistent", True):
                ev["passed"] = False
                ev["llm_rejected"] = True
                ev["scores"]["grounding"] = 0.0
                ev["total_score"] = min(float(ev["total_score"]), 5.0)
                ev["feedback"].extend(llm_judge_out.get("issues") or ["Giám khảo LLM phát hiện mâu thuẫn"])

        history.append(
            {
                "round": round_idx,
                "draft": current_draft,
                "evaluation": ev,
                "llm_judge": llm_judge_out,
            }
        )

        # Theo dõi điểm cải thiện qua các vòng
        score = float(ev["total_score"])
        improved = score > highest_seen_score
        if improved:
            highest_seen_score = score

        # CHỈ chọn best_draft trong các bản ĐÃ ĐẠT (ev["passed"] == True)
        if ev["passed"]:
            if best_eval is None or score > float(best_eval["total_score"]):
                best_draft = current_draft
                best_eval = ev
                best_round = round_idx
            stop_reason = "accepted"
            break

        # Lưu riêng bản chưa đạt điểm cao nhất chỉ để phục vụ người xem xét/debug
        if best_failed_eval is None or score > float(best_failed_eval["total_score"]):
            best_failed_draft = current_draft
            best_failed_eval = ev
            best_failed_round = round_idx

        if round_idx > 1 and not improved:
            stop_reason = "no_improvement"
            break
        if round_idx == max_rounds:
            stop_reason = "max_rounds"
            break

        # Sửa dựa trên feedback cụ thể
        if reviser_fn is not None:
            current_draft = reviser_fn(current_draft, ev, worker_outputs)
        else:
            r_prompt = (
                f"worker_outputs:\n{json.dumps(worker_outputs, ensure_ascii=False, indent=2)}\n\n"
                f"draft hiện tại (vòng {round_idx}, điểm {ev['total_score']}/10):\n"
                f"{json.dumps(current_draft, ensure_ascii=False, indent=2)}\n\n"
                f"feedback cụ thể cần sửa:\n- " + "\n- ".join(ev["feedback"])
            )
            r_resp = llm(GENERATOR_SYSTEM, r_prompt, output_tokens=800)
            total_tokens += extract_usage(r_resp)["total_tokens"]
            current_draft = parse_json_object(extract_text(r_resp))

    accepted = best_draft is not None
    status = "accepted" if accepted else "no_passing_draft"
    return {
        "status": status,
        "accepted": accepted,
        "stop_reason": stop_reason,
        "rounds_run": len(history),
        "max_rounds": max_rounds,
        "best_round": best_round,
        "best_draft": best_draft,
        "best_evaluation": best_eval,
        "best_failed_round": None if accepted else best_failed_round,
        "best_failed_draft": None if accepted else best_failed_draft,
        "best_failed_evaluation": None if accepted else best_failed_eval,
        "last_round_score": history[-1]["evaluation"]["total_score"],
        "history": history,
        "total_tokens": total_tokens,
    }
