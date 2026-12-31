"""W02 — Parallel & Evaluator Workflows (Case study: Parallel test and security review).

Các cải tiến hoàn chỉnh:
- Sectioning (test_review || security_review, hard cap max_workers=2)
- Voting (chạy lặp cùng tác vụ k lần song song + fan-in vote)
- Khử trùng finding thông minh (giao citation chuẩn hóa + Jaccard token overlap trên title)
- 4 chiến lược fan-in: merge, rank, vote, judge (+ LLM-as-a-Judge tùy chọn)
- Evaluator-Optimizer loop có giới hạn vòng lặp cứng (MAX_EVAL_ITERATIONS = 2)
  & rubric thích nghi theo độ phức tạp PR (min_per_dim, action signal, duplicate penalty)
- Hallucination guard xác định: mọi finding bắt buộc có citations[] là substring nguyên văn
- Tách bạch `api_latency_s` vs `wait_s` (rate-limit lock) và `effective_parallel_latency_s`
- Đo chất lượng (defect recall + precision) vs chi phí (`cost_usd`, `cost_per_defect_usd`, `quality_per_1k_tokens`)
"""
from __future__ import annotations

import json
import math
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from gemini import MODEL, ModelError, call_model, extract_text, extract_usage, parse_json_object

MAX_PARALLEL_WORKERS = 2
MAX_VOTE_WORKERS = 3
MAX_EVAL_ITERATIONS = 2
RUBRIC_PASS_THRESHOLD = 0.85
RUN_TIMEOUT_SECONDS = 120.0
# Timeout RIÊNG của từng nhánh song song: nhánh treo bị cắt, nhánh kia vẫn trả kết quả.
BRANCH_TIMEOUT_SECONDS: dict[str, float] = {"test_review": 45.0, "security_review": 45.0}
VOTE_TIMEOUT_SECONDS = 45.0
DEFAULT_DLQ_PATH = Path(__file__).parent / "dlq.jsonl"

VALID_CATEGORIES = ("test", "security")
VALID_SEVERITIES = ("critical", "high", "medium", "low")
SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}

STOPWORDS = {
    "của", "cho", "với", "khi", "trong", "không", "được", "các", "một", "làm",
    "the", "and", "for", "with", "that", "from", "thiếu", "lỗi", "kiểm", "tra",
}

ACTION_SIGNAL_RE = re.compile(
    r"(test|assert|mock|http|400|401|403|404|409|500|502|parameterized|prepared|"
    r"transaction|lock|hmac|token|audit|mask|validate|schema|idempoten|rollback|verify|"
    r"owner|user_id|sở hữu|phân quyền|kiểm tra quyền|role|admin|reject|forbid|escape|bind)",
    flags=re.IGNORECASE,
)

SHARED_SYSTEM_PREFIX = (
    "Bạn là kỹ sư review code cấp senior cho hệ thống đặt phòng họp BookRoom. "
    "CHỈ trả về đúng một JSON object hợp lệ, không kèm giải thích ngoài JSON. "
    "Mọi citation PHẢI là đoạn code/text nguyên văn có thật trong đoạn mã được cung cấp (exact substring). "
    "Không bịa tên hàm, dòng code hay biến không tồn tại."
)

SINGLE_PASS_INSTRUCTIONS = (
    "Thực hiện đồng thời review kiểm thử (test) và review bảo mật (security). "
    "Trả về JSON theo schema: "
    '{"findings":[{"id":"F1","category":"test|security","severity":"critical|high|medium|low",'
    '"title":"ngắn gọn","detail":"mô tả rủi ro","suggestion":"cách sửa/test cụ thể kèm HTTP code hoặc kỹ thuật",'
    '"citations":["trích nguyên văn từ code"]}]}'
)

TEST_BRANCH_INSTRUCTIONS = (
    "Nhiệm vụ HẸP: CHỈ phân tích khoảng trống kiểm thử (test coverage gaps) CÓ BẰNG CHỨNG TRỰC TIẾP trong đoạn mã được cung cấp. "
    "KHÔNG liệt kê checklist chung chung nếu không liên quan trực tiếp đến dòng code cụ thể. "
    "KHÔNG đưa lỗ hổng bảo mật vào danh sách này (nhánh khác đã phụ trách bảo mật). "
    "Mỗi finding chỉ tập trung vào ĐÚNG MỘT kịch bản kiểm thử bị thiếu. "
    "Trả về JSON theo schema: "
    '{"findings":[{"id":"T1","category":"test","severity":"critical|high|medium|low",'
    '"title":"ngắn gọn","detail":"mô tả lỗ hổng test","suggestion":"kịch bản test cụ thể cần thêm (assert/HTTP code)",'
    '"citations":["trích nguyên văn từ code"]}]}'
)

SECURITY_BRANCH_INSTRUCTIONS = (
    "Nhiệm vụ HẸP: CHỈ phân tích lỗ hổng bảo mật (security risks) CÓ BẰNG CHỨNG TRỰC TIẾP trong đoạn mã được cung cấp. "
    "KHÔNG liệt kê rủi ro giả định không xuất hiện trong code. "
    "Mỗi finding chỉ tập trung vào ĐÚNG MỘT lỗ hổng bảo mật cụ thể. "
    "Trả về JSON theo schema: "
    '{"findings":[{"id":"S1","category":"security","severity":"critical|high|medium|low",'
    '"title":"ngắn gọn","detail":"mô tả rủi ro bảo mật","suggestion":"biện pháp khắc phục kỹ thuật cụ thể",'
    '"citations":["trích nguyên văn từ code"]}]}'
)

REFINER_INSTRUCTIONS = (
    "Bạn là bước tinh chỉnh (Refiner) sau khi Evaluator chấm rubric chưa đạt. "
    "Hãy giữ lại các finding hợp lệ đã có và CHỈ bổ sung đúng những lỗ hổng trọng tâm còn thiếu được nêu trong feedback. "
    "KHÔNG lặp lại ý cũ, KHÔNG xẻ nhỏ một lỗi thành nhiều finding, KHÔNG thêm nhận xét phụ không có bằng chứng trực tiếp trong code. "
    "Mọi finding phải có citations nguyên văn từ code và suggestion kỹ thuật cụ thể. "
    "Trả về JSON theo schema: "
    '{"findings":[{"id":"F1","category":"test|security","severity":"critical|high|medium|low",'
    '"title":"ngắn gọn","detail":"mô tả rủi ro","suggestion":"cách sửa/test cụ thể kèm HTTP code hoặc kỹ thuật",'
    '"citations":["trích nguyên văn từ code"]}]}'
)

JUDGE_INSTRUCTIONS = (
    "Bạn là giám khảo độc lập (LLM-as-a-Judge) chấm chất lượng bản review PR (test + security). "
    "Chấm từ 1 đến 5 cho: test_depth, security_depth, actionability, overall. "
    "Liệt kê shallow_findings nếu có nhận xét chung chung. CHỈ trả về JSON: "
    '{"test_depth":4,"security_depth":5,"actionability":4,"overall":4.3,'
    '"shallow_findings":[],"rationale":"1 câu ngắn gọn"}'
)


@dataclass
class StageTrace:
    stage: str
    branch: str
    iteration: int
    status: str
    latency_s: float = 0.0
    api_latency_s: float = 0.0
    wait_s: float = 0.0
    attempts: int = 1
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    error: str | None = None


@dataclass
class WorkflowResult:
    run_id: str
    pr_id: str
    mode: str
    status: str
    findings: list[dict] = field(default_factory=list)
    dropped_findings: list[dict] = field(default_factory=list)
    reconciliation: dict = field(default_factory=dict)
    rubric: dict = field(default_factory=dict)
    quality: dict = field(default_factory=dict)
    iterations_used: int = 0
    max_iterations: int = 0
    total_tokens: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    cost_usd: float = 0.0
    latency_s: float = 0.0
    api_latency_s: float = 0.0
    wait_s: float = 0.0
    effective_parallel_latency_s: float = 0.0
    traces: list[StageTrace] = field(default_factory=list)
    dlq_reason: str | None = None
    model: str = MODEL

    def to_dict(self) -> dict:
        return asdict(self)


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _content_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9à-ỹ]+", " ", str(text or "").lower()).strip()
    return {t for t in cleaned.split() if len(t) > 2 and t not in STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _citations_overlap(cits_a: list[str], cits_b: list[str]) -> bool:
    na = [_norm_ws(c).lower() for c in cits_a if len(_norm_ws(c)) >= 10]
    nb = [_norm_ws(c).lower() for c in cits_b if len(_norm_ws(c)) >= 10]
    for ca in na:
        for cb in nb:
            if ca == cb or (len(ca) >= 16 and ca in cb) or (len(cb) >= 16 and cb in ca):
                return True
    return False


def are_findings_duplicate(a: dict, b: dict) -> bool:
    """Khử trùng ngữ nghĩa nhẹ: cùng category + (overlap token title HOẶC trùng citation + từ khóa liên quan)."""
    if a.get("category") != b.get("category"):
        return False
    ta = _content_tokens(a.get("title", ""))
    tb = _content_tokens(b.get("title", ""))
    title_sim = _jaccard(ta, tb)
    if title_sim >= 0.45:
        return True
    if _citations_overlap(a.get("citations", []), b.get("citations", [])):
        detail_sim = _jaccard(
            ta | _content_tokens(a.get("detail", "")),
            tb | _content_tokens(b.get("detail", "")),
        )
        if title_sim >= 0.20 or detail_sim >= 0.28:
            return True
    return False


def compute_remaining_timeout(deadline: float, per_call_cap: float = 60.0) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Đã vượt quá thời gian tối đa của workflow")
    return max(1.0, min(per_call_cap, remaining))


def append_dlq(record: dict, dlq_path: Path | None = DEFAULT_DLQ_PATH) -> None:
    if dlq_path is None:
        return
    dlq_path.parent.mkdir(parents=True, exist_ok=True)
    with dlq_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def validate_pr_input(pr: dict) -> list[str]:
    errors: list[str] = []
    for key in ("id", "title", "code"):
        if not str(pr.get(key) or "").strip():
            errors.append(f"Thiếu trường bắt buộc: {key}")
    return errors


def _format_pr_prompt(pr: dict, instructions: str, extra: str = "") -> str:
    parts = [
        instructions,
        "",
        f"PR ID: {pr.get('id')}",
        f"Tiêu đề: {pr.get('title')}",
        f"Mô tả thay đổi: {pr.get('diff_summary', '')}",
        "Mã nguồn:",
        "```python",
        str(pr.get("code") or ""),
        "```",
    ]
    if extra:
        parts.extend(["", extra])
    return "\n".join(parts)


def validate_findings_output(
    raw_payload: dict,
    source_code: str,
    *,
    allowed_categories: tuple[str, ...] = VALID_CATEGORIES,
) -> tuple[list[dict], list[dict]]:
    """Hallucination guard xác định: lọc schema hợp lệ và kiểm tra citation là substring nguyên văn."""
    items = raw_payload.get("findings")
    if not isinstance(items, list):
        return [], [{"reason": "findings không phải list", "raw": str(raw_payload)[:200]}]

    source_norm = _norm_ws(source_code)
    kept: list[dict] = []
    dropped: list[dict] = []

    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            dropped.append({"reason": "finding không phải object", "index": idx})
            continue
        category = str(item.get("category") or "").strip().lower()
        severity = str(item.get("severity") or "medium").strip().lower()
        title = str(item.get("title") or "").strip()
        detail = str(item.get("detail") or "").strip()
        suggestion = str(item.get("suggestion") or "").strip()
        citations = item.get("citations")

        if category not in allowed_categories:
            dropped.append({"title": title, "reason": f"category không hợp lệ: {category}"})
            continue
        if severity not in VALID_SEVERITIES:
            severity = "medium"
        if not title or not detail:
            dropped.append({"title": title, "reason": "thiếu title hoặc detail"})
            continue
        if not isinstance(citations, list) or not citations:
            dropped.append({"title": title, "reason": "thiếu citations"})
            continue

        valid_cits: list[str] = []
        bad_cits: list[str] = []
        for c in citations:
            c_str = str(c or "").strip()
            if c_str and _norm_ws(c_str) in source_norm:
                valid_cits.append(c_str)
            else:
                bad_cits.append(c_str)

        if not valid_cits:
            dropped.append(
                {
                    "title": title,
                    "reason": "citation bịa / không khớp nguyên văn code",
                    "bad_citations": bad_cits,
                }
            )
            continue

        kept.append(
            {
                "id": str(item.get("id") or f"{category[0].upper()}{idx}"),
                "category": category,
                "severity": severity,
                "title": title,
                "detail": detail,
                "suggestion": suggestion,
                "citations": valid_cits,
            }
        )

    return kept, dropped


def fan_in_merge(branch_findings: list[list[dict]]) -> list[dict]:
    """Chiến lược fan-in MERGE: gộp nhiều nhánh bằng khử trùng ngữ nghĩa + citation."""
    merged: list[dict] = []
    for group in branch_findings:
        for f in group:
            matched_idx = None
            for idx, existing in enumerate(merged):
                if are_findings_duplicate(existing, f):
                    matched_idx = idx
                    break
            if matched_idx is not None:
                existing = merged[matched_idx]
                if SEVERITY_RANK.get(f["severity"], 0) > SEVERITY_RANK.get(existing["severity"], 0):
                    existing["severity"] = f["severity"]
                for cit in f.get("citations", []):
                    if cit not in existing["citations"]:
                        existing["citations"].append(cit)
                if len(str(f.get("suggestion") or "")) > len(str(existing.get("suggestion") or "")):
                    existing["suggestion"] = f["suggestion"]
            else:
                merged.append({**f, "citations": list(f.get("citations", []))})
    return merged


TEST_SIGNAL_RE = re.compile(r"(\btest|kiểm thử|kịch bản|assert|coverage)", flags=re.IGNORECASE)


def reconcile_findings(findings: list[dict]) -> tuple[list[dict], dict]:
    """Đối chiếu CHÉO nhánh test và nhánh security sau khi gộp (xác định, không gọi LLM).

    Với mỗi cặp test/security cùng trỏ vào một đoạn code:
    1. Finding của nhánh test không hề nói về kiểm thử -> báo lại lỗi security, bỏ bản trùng.
    2. Còn lại -> liên kết hai finding với nhau (hai nhánh cùng xác nhận một vị trí).
    3. Hai nhánh đánh severity khác nhau -> lấy mức cao hơn và ghi lại quyết định.
    Rủi ro security critical/high không có test nào liên quan được nêu tên ở `untested_security_risks`.
    """
    items = [{**f, "citations": list(f.get("citations") or [])} for f in findings]
    for f in items:
        f.pop("related_ids", None)
    # id do model đặt có thể trùng giữa các vòng/nhánh -> cấp lại id duy nhất, ổn định theo thứ tự.
    seen: set[str] = set()
    counters = {"test": 0, "security": 0}
    for f in items:
        prefix = "T" if f.get("category") == "test" else "S"
        fid = str(f.get("id") or "")
        while not fid or fid in seen:
            counters[f["category"]] += 1
            fid = f"{prefix}{counters[f['category']]}"
        f["id"] = fid
        seen.add(fid)

    tests = [f for f in items if f.get("category") == "test"]
    secs = [f for f in items if f.get("category") == "security"]
    links: list[dict] = []
    conflicts: list[dict] = []
    removed: list[dict] = []
    for t in tests:
        overlaps = [s for s in secs if _citations_overlap(t["citations"], s["citations"])]
        if not overlaps:
            continue
        has_test_signal = TEST_SIGNAL_RE.search(f"{t.get('title', '')} {t.get('detail', '')} {t.get('suggestion', '')}")
        # Cùng đoạn code chưa đủ để coi là trùng: nội dung cũng phải giống finding security.
        same = [s for s in overlaps if are_findings_duplicate({**t, "category": "security"}, s)]
        if same and not has_test_signal:
            removed.append(
                {
                    "id": t["id"],
                    "title": t.get("title", ""),
                    "duplicate_of": same[0]["id"],
                    "reason": "Nhánh test báo lại lỗi security ở cùng đoạn code, không nêu kịch bản kiểm thử",
                }
            )
            continue
        for s in overlaps:
            t.setdefault("related_ids", []).append(s["id"])
            s.setdefault("related_ids", []).append(t["id"])
            links.append({"test_id": t["id"], "security_id": s["id"]})
        top = max((t, *overlaps), key=lambda f: SEVERITY_RANK.get(f["severity"], 0))["severity"]
        if t["severity"] != top:
            conflicts.append(
                {
                    "id": t["id"],
                    "against": [s["id"] for s in overlaps],
                    "from": t["severity"],
                    "to": top,
                    "reason": "Hai nhánh đánh mức độ khác nhau cho cùng đoạn code, lấy mức cao hơn",
                }
            )
            t["severity"] = top

    removed_ids = {r["id"] for r in removed}
    kept = [f for f in items if f["id"] not in removed_ids]
    untested = [
        {"id": s["id"], "title": s.get("title", ""), "severity": s["severity"]}
        for s in secs
        if s["severity"] in ("critical", "high") and not s.get("related_ids")
    ]
    return fan_in_rank(kept), {
        "links": links,
        "severity_conflicts": conflicts,
        "cross_branch_duplicates": removed,
        "untested_security_risks": untested,
    }


def fan_in_rank(findings: list[dict]) -> list[dict]:
    """Chiến lược fan-in RANK: ưu tiên severity cao, suggestion có hành động kỹ thuật và nhiều citation."""
    return sorted(
        findings,
        key=lambda f: (
            -SEVERITY_RANK.get(f.get("severity", "low"), 1),
            -int(bool(ACTION_SIGNAL_RE.search(str(f.get("suggestion") or "")))),
            -len(f.get("citations") or []),
            f.get("category", ""),
            f.get("title", ""),
        ),
    )


def fan_in_vote(samples: list[list[dict]], min_votes: int = 2) -> list[dict]:
    """Chiến lược fan-in VOTE: cụm finding trùng ngữ nghĩa/citation giữa các mẫu độc lập."""
    clusters: list[dict] = []
    for s_idx, sample in enumerate(samples):
        for f in sample:
            target = None
            for cl in clusters:
                if are_findings_duplicate(cl["representative"], f):
                    target = cl
                    break
            if target is None:
                clusters.append({"representative": {**f, "citations": list(f.get("citations", []))}, "voters": {s_idx}})
            else:
                target["voters"].add(s_idx)
                rep = target["representative"]
                if SEVERITY_RANK.get(f["severity"], 0) > SEVERITY_RANK.get(rep["severity"], 0):
                    rep["severity"] = f["severity"]

    consensus: list[dict] = []
    for cl in clusters:
        votes = len(cl["voters"])
        if votes >= min_votes:
            chosen = dict(cl["representative"])
            chosen["votes"] = votes
            consensus.append(chosen)
    return fan_in_rank(consensus)


def evaluate_rubric(
    findings: list[dict],
    source_code: str,
    dropped_count: int = 0,
    *,
    min_per_dim: int = 2,
    dimensions: tuple[str, ...] = VALID_CATEGORIES,
) -> dict:
    """Chấm rubric xác định thích nghi theo độ phức tạp PR & phạm vi dimension (test/security hoặc chỉ 1 nhánh)."""
    source_norm = _norm_ws(source_code)
    total = len(findings)
    has_test = sum(1 for f in findings if f.get("category") == "test")
    has_security = sum(1 for f in findings if f.get("category") == "security")
    grounded = sum(
        1
        for f in findings
        if f.get("citations") and all(_norm_ws(c) in source_norm for c in f["citations"])
    )
    actionable = sum(
        1
        for f in findings
        if len(str(f.get("suggestion") or "").strip()) >= 16
        and ACTION_SIGNAL_RE.search(str(f.get("suggestion") or ""))
    )

    dup_pairs = 0
    for i in range(total):
        for j in range(i + 1, total):
            if are_findings_duplicate(findings[i], findings[j]):
                dup_pairs += 1

    grounded_rate = (grounded / total) if total else 0.0
    actionable_rate = (actionable / total) if total else 0.0

    need_test = "test" in dimensions
    need_sec = "security" in dimensions
    cov_scores: list[float] = []
    if need_test:
        cov_scores.append(min(1.0, has_test / float(min_per_dim)))
    if need_sec:
        cov_scores.append(min(1.0, has_security / float(min_per_dim)))
    avg_cov = (sum(cov_scores) / len(cov_scores)) if cov_scores else 0.0

    score = 0.60 * avg_cov + 0.25 * grounded_rate + 0.15 * actionable_rate
    if dropped_count > 0:
        score = max(0.0, score - min(0.15, 0.05 * dropped_count))
    if dup_pairs > 0:
        score = max(0.0, score - min(0.15, 0.05 * dup_pairs))

    feedback: list[str] = []
    if need_test and has_test < min_per_dim:
        feedback.append(f"Thiếu độ phủ kiểm thử: mới có {has_test}/{min_per_dim} test gap cụ thể.")
    if need_sec and has_security < min_per_dim:
        feedback.append(f"Thiếu độ phủ bảo mật: mới có {has_security}/{min_per_dim} rủi ro security cụ thể.")
    if grounded_rate < 1.0:
        feedback.append("Một số finding thiếu citation nguyên văn khớp mã nguồn.")
    if actionable_rate < 1.0:
        feedback.append("Một số finding thiếu suggestion kỹ thuật cụ thể (cần HTTP code, tên kỹ thuật hoặc assert/test).")
    if dropped_count > 0:
        feedback.append(f"Có {dropped_count} finding bị loại do sai schema hoặc citation bịa.")
    if dup_pairs > 0:
        feedback.append(f"Phát hiện {dup_pairs} cặp finding trùng ý cần gộp gọn.")

    passed = (
        score >= RUBRIC_PASS_THRESHOLD
        and (not need_test or has_test >= min_per_dim)
        and (not need_sec or has_security >= min_per_dim)
        and grounded_rate == 1.0
    )
    return {
        "score": round(score, 3),
        "threshold": RUBRIC_PASS_THRESHOLD,
        "min_per_dim": min_per_dim,
        "dimensions": list(dimensions),
        "passed": passed,
        "test_count": has_test,
        "security_count": has_security,
        "grounded_rate": round(grounded_rate, 3),
        "actionable_rate": round(actionable_rate, 3),
        "duplicate_pairs": dup_pairs,
        "dropped_count": dropped_count,
        "feedback": feedback,
    }


def fan_in_judge(candidates: list[dict], source_code: str, *, min_per_dim: int = 2) -> dict:
    """Chiến lược fan-in JUDGE xác định: chọn bản có điểm rubric cao nhất (phá hòa theo ít token hơn)."""
    if not candidates:
        raise ValueError("Không có candidate nào để judge")
    scored = []
    for cand in candidates:
        rubric = evaluate_rubric(
            cand.get("findings", []),
            source_code,
            cand.get("dropped_count", 0),
            min_per_dim=min_per_dim,
        )
        scored.append((rubric["score"], -cand.get("total_tokens", 0), cand, rubric))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    best = dict(scored[0][2])
    best["rubric"] = scored[0][3]
    return best


def run_llm_judge(pr: dict, findings: list[dict], *, caller: Callable = call_model, timeout_s: float = 30.0) -> dict:
    """LLM-as-a-Judge tùy chọn chấm chiều sâu & actionability của bản review."""
    prompt = _format_pr_prompt(
        pr,
        JUDGE_INSTRUCTIONS,
        extra=f"Bản review cần chấm:\n{json.dumps({'findings': findings}, ensure_ascii=False)}",
    )
    try:
        response = caller(system=SHARED_SYSTEM_PREFIX, prompt=prompt, timeout=timeout_s)
        usage = extract_usage(response)
        parsed = parse_json_object(extract_text(response))
        overall = parsed.get("overall")
        if isinstance(overall, bool) or not isinstance(overall, (int, float)) or not 1 <= overall <= 5:
            return {
                "status": "error",
                "error": f"overall không hợp lệ: {overall!r}",
                "input_tokens": int(usage["input_tokens"]),
                "output_tokens": int(usage["output_tokens"]),
                "total_tokens": int(usage["total_tokens"]),
                "cost_usd": float(usage["cost_usd"]),
            }
        shallow = parsed.get("shallow_findings")
        return {
            "status": "ok",
            "test_depth": parsed.get("test_depth"),
            "security_depth": parsed.get("security_depth"),
            "actionability": parsed.get("actionability"),
            "overall": overall,
            "shallow_findings": shallow if isinstance(shallow, list) else ([str(shallow)] if shallow else []),
            "rationale": str(parsed.get("rationale") or ""),
            "input_tokens": int(usage["input_tokens"]),
            "output_tokens": int(usage["output_tokens"]),
            "total_tokens": int(usage["total_tokens"]),
            "cost_usd": float(usage["cost_usd"]),
        }
    except (ModelError, ValueError, json.JSONDecodeError) as e:
        return {"status": "error", "error": str(e), "total_tokens": 0, "cost_usd": 0.0}


def grade_against_ground_truth(
    findings: list[dict],
    pr: dict,
    rubric: dict,
    cost_usd: float = 0.0,
    *,
    dimensions: tuple[str, ...] = VALID_CATEGORIES,
) -> dict:
    """Chấm chất lượng xác định 1–1 (greedy theo số keyword khớp) để tránh 1 finding rộng thổi phồng recall."""
    planted = [d for d in (pr.get("planted_defects") or []) if d.get("dimension") in dimensions]
    # Xây danh sách cặp (score, defect_idx, finding_idx) để ghép 1–1 công bằng.
    candidates: list[tuple[int, int, int]] = []
    for d_idx, defect in enumerate(planted):
        dim = defect.get("dimension")
        keywords = [k.lower() for k in defect.get("keywords", [])]
        # Mỗi nhóm trong `require` phải có ít nhất 1 từ khớp (chặn khớp nhầm bởi 1 từ quá chung).
        require = [[k.lower() for k in group] for group in defect.get("require", [])]
        for f_idx, f in enumerate(findings):
            if dim and f.get("category") != dim:
                continue
            # Chỉ chấm trên title + detail: suggestion hay nhắc lại tên biến/mã HTTP nên dễ khớp nhầm.
            blob = f"{f.get('title') or ''} {f.get('detail') or ''}".lower()
            hits = sum(1 for k in keywords if k in blob)
            if not all(any(k in blob for k in group) for group in require):
                hits = 0
            if hits > 0:
                candidates.append((hits, d_idx, f_idx))

    candidates.sort(key=lambda x: x[0], reverse=True)
    matched_defects_set: set[int] = set()
    matched_finding_idxs: set[int] = set()
    for _hits, d_idx, f_idx in candidates:
        if d_idx in matched_defects_set or f_idx in matched_finding_idxs:
            continue
        matched_defects_set.add(d_idx)
        matched_finding_idxs.add(f_idx)

    matched_ids = [planted[i]["id"] for i in range(len(planted)) if i in matched_defects_set]
    missed_ids = [planted[i]["id"] for i in range(len(planted)) if i not in matched_defects_set]

    recall = (len(matched_ids) / len(planted)) if planted else 1.0
    precision = (len(matched_finding_idxs) / len(findings)) if findings else 0.0
    grounded = float(rubric.get("grounded_rate", 0.0))
    rubric_score = float(rubric.get("score", 0.0))
    composite = round((0.60 * recall + 0.25 * rubric_score + 0.15 * grounded) * 100, 1)
    cost_per_defect = round(cost_usd / len(matched_ids), 6) if matched_ids else None
    return {
        "dimensions": list(dimensions),
        "matched_defects": matched_ids,
        "missed_defects": missed_ids,
        "matched_count": len(matched_ids),
        "defect_recall": round(recall, 3),
        "precision_estimate": round(precision, 3),
        "grounded_rate": round(grounded, 3),
        "rubric_score": round(rubric_score, 3),
        "composite_quality": composite,
        "cost_per_defect_usd": cost_per_defect,
    }


def _aggregate_usage(result: WorkflowResult) -> None:
    result.input_tokens = sum(t.input_tokens for t in result.traces)
    result.output_tokens = sum(t.output_tokens for t in result.traces)
    result.cached_tokens = sum(t.cached_tokens for t in result.traces)
    result.total_tokens = sum(t.total_tokens for t in result.traces)
    result.cost_usd = round(sum(t.cost_usd for t in result.traces), 6)
    result.api_latency_s = round(sum(t.api_latency_s for t in result.traces), 2)
    result.wait_s = round(sum(t.wait_s for t in result.traces), 2)

    par_traces = [t.api_latency_s for t in result.traces if t.stage in ("parallel_review", "vote_security")]
    if par_traces:
        ref_traces = sum(t.api_latency_s for t in result.traces if t.stage == "evaluator_refiner")
        result.effective_parallel_latency_s = round(max(par_traces) + ref_traces, 2)
    else:
        result.effective_parallel_latency_s = result.api_latency_s


def _invoke_stage(
    *,
    stage: str,
    branch: str,
    iteration: int,
    system: str,
    prompt: str,
    source_code: str,
    allowed_categories: tuple[str, ...],
    caller: Callable,
    deadline: float,
) -> tuple[list[dict], list[dict], StageTrace]:
    t0 = time.monotonic()
    try:
        remaining = compute_remaining_timeout(deadline)
        response = caller(system=system, prompt=prompt, timeout=remaining)
        usage = extract_usage(response)
        raw_text = extract_text(response)
        parsed = parse_json_object(raw_text)
        kept, dropped = validate_findings_output(
            parsed, source_code, allowed_categories=allowed_categories
        )
        api_s = round(float(response.get("_api_latency_s") or response.get("_latency_s") or (time.monotonic() - t0)), 2)
        wait_s = round(float(response.get("_wait_s") or 0.0), 2)
        trace = StageTrace(
            stage=stage,
            branch=branch,
            iteration=iteration,
            status="ok",
            latency_s=round(api_s + wait_s, 2),
            api_latency_s=api_s,
            wait_s=wait_s,
            attempts=int(response.get("_attempts") or 1),
            input_tokens=int(usage["input_tokens"]),
            output_tokens=int(usage["output_tokens"]),
            cached_tokens=int(usage["cached_tokens"]),
            total_tokens=int(usage["total_tokens"]),
            cost_usd=float(usage["cost_usd"]),
        )
        return kept, dropped, trace
    except TimeoutError as e:
        trace = StageTrace(
            stage=stage,
            branch=branch,
            iteration=iteration,
            status="timeout",
            latency_s=round(time.monotonic() - t0, 2),
            error=str(e),
        )
        return [], [], trace
    except (ModelError, ValueError, json.JSONDecodeError) as e:
        trace = StageTrace(
            stage=stage,
            branch=branch,
            iteration=iteration,
            status="error",
            latency_s=round(time.monotonic() - t0, 2),
            error=str(e),
        )
        return [], [], trace


def _collect_branch(
    future, *, stage: str, branch: str, started: float, deadline: float
) -> tuple[list[dict], list[dict], StageTrace]:
    """Lấy kết quả 1 nhánh, không chờ quá hạn riêng của nhánh đó."""
    try:
        return future.result(timeout=max(0.0, deadline - time.monotonic()))
    except FutureTimeoutError:
        return [], [], StageTrace(
            stage=stage,
            branch=branch,
            iteration=0,
            status="timeout",
            latency_s=round(time.monotonic() - started, 2),
            error=f"Nhánh {branch} vượt timeout riêng {deadline - started:.1f}s",
        )


def _pr_min_per_dim(pr: dict) -> int:
    return int(pr.get("min_per_dim") or 2)


def run_single_pass(
    pr: dict,
    *,
    caller: Callable = call_model,
    timeout_s: float = RUN_TIMEOUT_SECONDS,
    dlq_path: Path | None = DEFAULT_DLQ_PATH,
) -> WorkflowResult:
    """Baseline: 1 lượt gọi LLM làm cả test review và security review."""
    run_id = f"w02-single-{uuid.uuid4().hex[:8]}"
    t0 = time.monotonic()
    res = WorkflowResult(run_id=run_id, pr_id=str(pr.get("id") or "unknown"), mode="single_pass", status="pending")

    input_errors = validate_pr_input(pr)
    if input_errors:
        res.status = "stopped_input_gate"
        res.dlq_reason = "; ".join(input_errors)
        append_dlq({"run_id": run_id, "pr_id": res.pr_id, "mode": res.mode, "stage": "input_gate", "errors": input_errors}, dlq_path)
        return res

    deadline = t0 + timeout_s
    kept, dropped, trace = _invoke_stage(
        stage="single_review",
        branch="all",
        iteration=0,
        system=SHARED_SYSTEM_PREFIX,
        prompt=_format_pr_prompt(pr, SINGLE_PASS_INSTRUCTIONS),
        source_code=pr["code"],
        allowed_categories=VALID_CATEGORIES,
        caller=caller,
        deadline=deadline,
    )
    res.traces.append(trace)
    _aggregate_usage(res)
    res.latency_s = round(time.monotonic() - t0, 2)

    if trace.status != "ok":
        res.status = "dlq_stage_error"
        res.dlq_reason = trace.error
        append_dlq({"run_id": run_id, "pr_id": res.pr_id, "mode": res.mode, "stage": trace.stage, "error": trace.error}, dlq_path)
        return res

    res.findings = fan_in_rank(kept)
    res.dropped_findings = dropped
    res.rubric = evaluate_rubric(res.findings, pr["code"], len(dropped), min_per_dim=_pr_min_per_dim(pr))
    res.quality = grade_against_ground_truth(res.findings, pr, res.rubric, cost_usd=res.cost_usd)
    res.status = "completed"
    return res


def run_parallel_sectioning(
    pr: dict,
    *,
    caller: Callable = call_model,
    timeout_s: float = RUN_TIMEOUT_SECONDS,
    dlq_path: Path | None = DEFAULT_DLQ_PATH,
    max_workers: int = MAX_PARALLEL_WORKERS,
    branch_timeouts: dict[str, float] | None = None,
) -> WorkflowResult:
    """Sectioning: 2 nhánh độc lập (test || security), mỗi nhánh có timeout riêng; merge -> đối chiếu chéo -> rank."""
    run_id = f"w02-par-{uuid.uuid4().hex[:8]}"
    t0 = time.monotonic()
    res = WorkflowResult(run_id=run_id, pr_id=str(pr.get("id") or "unknown"), mode="parallel_sectioning", status="pending")

    input_errors = validate_pr_input(pr)
    if input_errors:
        res.status = "stopped_input_gate"
        res.dlq_reason = "; ".join(input_errors)
        append_dlq({"run_id": run_id, "pr_id": res.pr_id, "mode": res.mode, "stage": "input_gate", "errors": input_errors}, dlq_path)
        return res

    deadline = t0 + timeout_s
    branches = [
        ("test_review", TEST_BRANCH_INSTRUCTIONS, ("test",)),
        ("security_review", SECURITY_BRANCH_INSTRUCTIONS, ("security",)),
    ]
    worker_cap = max(1, min(max_workers, MAX_PARALLEL_WORKERS))
    branch_results: list[list[dict]] = []
    all_dropped: list[dict] = []
    limits = {**BRANCH_TIMEOUT_SECONDS, **(branch_timeouts or {})}
    branch_deadlines = {name: min(deadline, t0 + limits[name]) for name, _, _ in branches}

    executor = ThreadPoolExecutor(max_workers=worker_cap)
    try:
        futures = {
            name: executor.submit(
                _invoke_stage,
                stage="parallel_review",
                branch=name,
                iteration=0,
                system=SHARED_SYSTEM_PREFIX,
                prompt=_format_pr_prompt(pr, instr),
                source_code=pr["code"],
                allowed_categories=cats,
                caller=caller,
                deadline=branch_deadlines[name],
            )
            for name, instr, cats in branches
        }
        for name, future in futures.items():
            kept, dropped, trace = _collect_branch(
                future, stage="parallel_review", branch=name, started=t0, deadline=branch_deadlines[name]
            )
            res.traces.append(trace)
            if trace.status == "ok":
                branch_results.append(kept)
                all_dropped.extend(dropped)
    finally:
        # Không chờ nhánh đã quá hạn; kết quả về muộn bị bỏ.
        executor.shutdown(wait=False, cancel_futures=True)

    _aggregate_usage(res)
    res.latency_s = round(time.monotonic() - t0, 2)

    failed_traces = [t for t in res.traces if t.status != "ok"]
    if len(failed_traces) == len(branches):
        res.status = "dlq_all_branches_failed"
        res.dlq_reason = "; ".join(str(t.error) for t in failed_traces)
        append_dlq({"run_id": run_id, "pr_id": res.pr_id, "mode": res.mode, "stage": "parallel_review", "error": res.dlq_reason}, dlq_path)
        return res

    merged = fan_in_merge(branch_results)
    res.findings, res.reconciliation = reconcile_findings(merged)
    res.dropped_findings = all_dropped
    res.rubric = evaluate_rubric(res.findings, pr["code"], len(all_dropped), min_per_dim=_pr_min_per_dim(pr))
    res.quality = grade_against_ground_truth(res.findings, pr, res.rubric, cost_usd=res.cost_usd)
    res.status = "completed_partial" if failed_traces else "completed"
    if failed_traces:
        res.dlq_reason = "; ".join(f"{t.branch}: {t.error}" for t in failed_traces)
        append_dlq({"run_id": run_id, "pr_id": res.pr_id, "mode": res.mode, "stage": "parallel_review_partial", "error": res.dlq_reason}, dlq_path)
    return res


def run_parallel_evaluator(
    pr: dict,
    *,
    caller: Callable = call_model,
    base_result: WorkflowResult | None = None,
    mode_name: str = "parallel_evaluator",
    max_iterations: int = MAX_EVAL_ITERATIONS,
    use_llm_judge_gate: bool = False,
    judge_min_overall: float = 4.5,
    timeout_s: float = RUN_TIMEOUT_SECONDS,
    dlq_path: Path | None = DEFAULT_DLQ_PATH,
) -> WorkflowResult:
    """Sectioning (hoặc bản nháp tùy chọn) + Evaluator-Optimizer loop có giới hạn vòng lặp cứng.

    Khi `use_llm_judge_gate=True`, gọi thêm LLM-as-a-Judge ngay trong vòng lặp để quyết định
    refine nếu điểm chiều sâu chưa đạt `judge_min_overall` hoặc có `shallow_findings`.
    """
    cap = max(1, min(max_iterations, MAX_EVAL_ITERATIONS))
    if base_result is None:
        base = run_parallel_sectioning(pr, caller=caller, timeout_s=timeout_s, dlq_path=dlq_path)
    else:
        base = base_result

    run_id = f"w02-eval-{uuid.uuid4().hex[:8]}"
    t0 = time.monotonic()
    res = WorkflowResult(
        run_id=run_id,
        pr_id=base.pr_id,
        mode=mode_name,
        status=base.status,
        findings=list(base.findings),
        dropped_findings=list(base.dropped_findings),
        reconciliation=dict(base.reconciliation),
        rubric=dict(base.rubric),
        quality=dict(base.quality),
        max_iterations=cap,
        traces=list(base.traces),
    )

    if base.status in ("stopped_input_gate", "dlq_all_branches_failed"):
        res.dlq_reason = base.dlq_reason
        return res

    min_per_dim = _pr_min_per_dim(pr)
    deadline = t0 + max(1.0, timeout_s - base.latency_s)
    best_findings = list(res.findings)
    best_rubric = dict(res.rubric)
    best_dropped = list(res.dropped_findings)

    for iteration in range(1, cap + 1):
        res.iterations_used = iteration
        extra_feedback: list[str] = []
        judge_passed = True

        if best_rubric.get("passed") and use_llm_judge_gate:
            try:
                j = run_llm_judge(pr, best_findings, caller=caller, timeout_s=compute_remaining_timeout(deadline, 30.0))
            except TimeoutError as e:
                j = {"status": "error", "error": str(e), "total_tokens": 0, "cost_usd": 0.0}
            if j.get("total_tokens"):
                res.traces.append(
                    StageTrace(
                        stage="llm_judge",
                        branch="judge",
                        iteration=iteration,
                        status=str(j["status"]),
                        input_tokens=int(j.get("input_tokens", 0)),
                        output_tokens=int(j.get("output_tokens", 0)),
                        total_tokens=int(j.get("total_tokens", 0)),
                        cost_usd=float(j.get("cost_usd", 0.0)),
                        error=j.get("error"),
                    )
                )
            if j.get("status") == "ok":
                overall = float(j.get("overall") or 0.0)
                shallow = j.get("shallow_findings") or []
                if overall < judge_min_overall or shallow:
                    judge_passed = False
                    extra_feedback.append(f"LLM Judge overall {overall}/{judge_min_overall}: {j.get('rationale', '')}")
                    if shallow:
                        extra_feedback.append(f"Finding còn nông cần làm sâu hơn: {', '.join(map(str, shallow))}")
                best_rubric["llm_judge"] = j

        if best_rubric.get("passed") and judge_passed:
            judge_state = (best_rubric.get("llm_judge") or {}).get("status")
            # Judge lỗi thì không được coi là judge đã duyệt: ghi rõ chỉ đạt rubric luật.
            judge_failed = use_llm_judge_gate and judge_state != "ok"
            res.status = "passed_rubric_judge_unavailable" if judge_failed else "passed_evaluator"
            break

        all_feedback = list(best_rubric.get("feedback", [])) + extra_feedback
        feedback_text = "\n".join(f"- {fb}" for fb in all_feedback)
        current_json = json.dumps({"findings": best_findings}, ensure_ascii=False)
        extra = (
            f"Bản nháp hiện tại (vòng {iteration - 1}):\n{current_json}\n\n"
            f"Feedback từ Evaluator (rubric {best_rubric.get('score')}/{RUBRIC_PASS_THRESHOLD}):\n"
            f"{feedback_text}"
        )
        untested = (res.reconciliation or {}).get("untested_security_risks") or []
        if untested:
            extra += "\n\nĐối chiếu 2 nhánh: các rủi ro security sau CHƯA có test tương ứng, hãy bổ sung test:\n"
            extra += "\n".join(f"- {u['title']}" for u in untested)
        kept, dropped, trace = _invoke_stage(
            stage="evaluator_refiner",
            branch="refine",
            iteration=iteration,
            system=SHARED_SYSTEM_PREFIX,
            prompt=_format_pr_prompt(pr, REFINER_INSTRUCTIONS, extra=extra),
            source_code=pr["code"],
            allowed_categories=VALID_CATEGORIES,
            caller=caller,
            deadline=deadline,
        )
        res.traces.append(trace)
        if trace.status != "ok":
            res.status = "max_iterations_reached" if iteration == cap else "dlq_refiner_error"
            res.dlq_reason = trace.error
            append_dlq({"run_id": run_id, "pr_id": res.pr_id, "mode": res.mode, "stage": "evaluator_refiner", "iteration": iteration, "error": trace.error}, dlq_path)
            break

        merged_raw, candidate_recon = reconcile_findings(fan_in_merge([best_findings, kept]))
        # Giới hạn số finding/nhánh để Refiner tập trung lỗi cốt lõi, tránh giảm precision do sinh thêm ý phụ.
        max_per_dim = min_per_dim + 1
        dim_counts: dict[str, int] = {}
        candidate_merged: list[dict] = []
        for f in merged_raw:
            cat = str(f.get("category") or "")
            if dim_counts.get(cat, 0) < max_per_dim:
                candidate_merged.append(f)
                dim_counts[cat] = dim_counts.get(cat, 0) + 1
        # Đối chiếu lại sau khi cắt bớt để liên kết không trỏ tới finding đã bị bỏ.
        candidate_merged, candidate_recon = reconcile_findings(candidate_merged)
        candidate_rubric = evaluate_rubric(candidate_merged, pr["code"], len(dropped), min_per_dim=min_per_dim)
        if candidate_rubric["score"] >= best_rubric.get("score", 0.0):
            best_findings = candidate_merged
            best_rubric = candidate_rubric
            best_dropped = dropped
            res.reconciliation = candidate_recon

        if best_rubric.get("passed") and not use_llm_judge_gate:
            res.status = "passed_evaluator"
            break
    else:
        res.status = "max_iterations_reached"
        detail_msg = "; ".join(best_rubric.get("feedback") or []) or f"score={best_rubric.get('score')} < {RUBRIC_PASS_THRESHOLD}"
        res.dlq_reason = f"Đạt giới hạn {cap} vòng lặp nhưng chưa đạt điều kiện rubric ({detail_msg})"
        append_dlq(
            {
                "run_id": run_id,
                "pr_id": res.pr_id,
                "mode": res.mode,
                "stage": "evaluator_loop_cap",
                "iterations": cap,
                "score": best_rubric.get("score"),
                "reason": res.dlq_reason,
            },
            dlq_path,
        )

    res.findings = best_findings
    res.dropped_findings = best_dropped
    res.rubric = best_rubric
    _aggregate_usage(res)
    res.quality = grade_against_ground_truth(res.findings, pr, res.rubric, cost_usd=res.cost_usd)
    res.latency_s = round(base.latency_s + (time.monotonic() - t0), 2)
    return res


def run_voting_security(
    pr: dict,
    *,
    samples: int = 3,
    min_votes: int = 2,
    caller: Callable = call_model,
    timeout_s: float = RUN_TIMEOUT_SECONDS,
    sample_timeout_s: float = VOTE_TIMEOUT_SECONDS,
    dlq_path: Path | None = DEFAULT_DLQ_PATH,
) -> WorkflowResult:
    """Voting: chạy cùng tác vụ security review k lần song song rồi lấy đồng thuận >= min_votes."""
    run_id = f"w02-vote-{uuid.uuid4().hex[:8]}"
    t0 = time.monotonic()
    k = max(1, min(samples, MAX_VOTE_WORKERS))
    res = WorkflowResult(run_id=run_id, pr_id=str(pr.get("id") or "unknown"), mode="voting_security", status="pending")
    input_errors = validate_pr_input(pr)
    if input_errors:
        res.status = "stopped_input_gate"
        res.dlq_reason = "; ".join(input_errors)
        append_dlq({"run_id": run_id, "pr_id": res.pr_id, "mode": res.mode, "stage": "input_gate", "errors": input_errors}, dlq_path)
        return res
    deadline = min(t0 + timeout_s, t0 + sample_timeout_s)
    sample_lists: list[list[dict]] = []
    all_dropped: list[dict] = []

    executor = ThreadPoolExecutor(max_workers=k)
    try:
        futures = [
            executor.submit(
                _invoke_stage,
                stage="vote_security",
                branch=f"sample-{i}",
                iteration=0,
                system=SHARED_SYSTEM_PREFIX,
                prompt=_format_pr_prompt(pr, SECURITY_BRANCH_INSTRUCTIONS),
                source_code=pr["code"],
                allowed_categories=("security",),
                caller=caller,
                deadline=deadline,
            )
            for i in range(1, k + 1)
        ]
        for i, future in enumerate(futures, start=1):
            kept, dropped, trace = _collect_branch(
                future, stage="vote_security", branch=f"sample-{i}", started=t0, deadline=deadline
            )
            res.traces.append(trace)
            if trace.status == "ok":
                sample_lists.append(kept)
                all_dropped.extend(dropped)
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    _aggregate_usage(res)
    res.latency_s = round(time.monotonic() - t0, 2)
    failed = [t for t in res.traces if t.status != "ok"]
    if len(sample_lists) < min_votes:
        # Không đủ phiếu thì "0 đồng thuận" không có nghĩa là code sạch.
        res.status = "dlq_no_quorum"
        res.dlq_reason = f"Chỉ có {len(sample_lists)}/{k} mẫu, cần >= {min_votes}: " + "; ".join(str(t.error) for t in failed)
        append_dlq({"run_id": run_id, "pr_id": res.pr_id, "mode": res.mode, "stage": "vote_security", "error": res.dlq_reason}, dlq_path)
        return res
    res.findings = fan_in_vote(sample_lists, min_votes=min_votes)
    res.dropped_findings = all_dropped
    res.rubric = evaluate_rubric(
        res.findings,
        pr["code"],
        len(all_dropped),
        min_per_dim=_pr_min_per_dim(pr),
        dimensions=("security",),
    )
    res.quality = grade_against_ground_truth(
        res.findings,
        pr,
        res.rubric,
        cost_usd=res.cost_usd,
        dimensions=("security",),
    )
    res.status = "completed_partial" if failed else "completed"
    return res


def summarize_quality_vs_cost(results: list[WorkflowResult]) -> list[dict]:
    """Tổng hợp bảng so sánh chất lượng (recall + precision) vs chi phí & độ trễ thực."""
    order = ["single_pass", "single_then_evaluator", "parallel_sectioning", "parallel_evaluator", "voting_security"]
    by_mode: dict[str, list[WorkflowResult]] = {}
    for r in results:
        by_mode.setdefault(r.mode, []).append(r)

    # Mỗi chế độ chỉ so với baseline trên ĐÚNG các PR mà nó đã chạy.
    base_by_pr = {r.pr_id: r for r in by_mode.get("single_pass", [])}
    summary: list[dict] = []
    for mode in order:
        group = by_mode.get(mode)
        if not group:
            continue
        n = len(group)
        avg_quality = sum(float(r.quality.get("composite_quality", 0.0)) for r in group) / n
        avg_recall = sum(float(r.quality.get("defect_recall", 0.0)) for r in group) / n
        avg_precision = sum(float(r.quality.get("precision_estimate", 0.0)) for r in group) / n
        avg_rubric = sum(float(r.rubric.get("score", 0.0)) for r in group) / n
        avg_tokens = sum(r.total_tokens for r in group) / n
        avg_cost = sum(r.cost_usd for r in group) / n
        avg_wall_lat = sum(r.latency_s for r in group) / n
        avg_api_lat = sum(r.api_latency_s for r in group) / n
        avg_wait = sum(r.wait_s for r in group) / n
        avg_eff_par = sum(r.effective_parallel_latency_s for r in group) / n
        total_matched = sum(int(r.quality.get("matched_count", 0)) for r in group)
        cost_per_defect = (sum(r.cost_usd for r in group) / total_matched) if total_matched else None
        q_per_1k = (avg_quality / (avg_tokens / 1000.0)) if avg_tokens > 0 else 0.0

        base = [base_by_pr[r.pr_id] for r in group if r.pr_id in base_by_pr]
        comparable = len(base) == n and mode != "voting_security"  # voting chỉ chấm security, khác thang điểm
        baseline_quality = sum(float(r.quality.get("composite_quality", 0.0)) for r in base) / n if comparable else None
        baseline_tokens = sum(r.total_tokens for r in base) / n if len(base) == n else None

        summary.append(
            {
                "mode": mode,
                "runs": n,
                "avg_quality": round(avg_quality, 1),
                "defects_found": total_matched,
                "defects_total": sum(len(r.quality.get("matched_defects", [])) + len(r.quality.get("missed_defects", [])) for r in group),
                "avg_defect_recall": round(avg_recall, 3),
                "avg_precision": round(avg_precision, 3),
                "avg_rubric_score": round(avg_rubric, 3),
                "avg_tokens": round(avg_tokens, 1),
                "avg_cost_usd": round(avg_cost, 6),
                "cost_per_defect_usd": round(cost_per_defect, 6) if cost_per_defect is not None else None,
                "avg_latency_s": round(avg_wall_lat, 2),
                "avg_api_latency_s": round(avg_api_lat, 2),
                "avg_wait_s": round(avg_wait, 2),
                "avg_effective_parallel_s": round(avg_eff_par, 2),
                "quality_per_1k_tokens": round(q_per_1k, 2),
                "quality_delta_vs_baseline": round(avg_quality - baseline_quality, 1) if baseline_quality is not None else None,
                "token_ratio_vs_baseline": round(avg_tokens / baseline_tokens, 2) if baseline_tokens else None,
            }
        )
    return summary


def summarize_variance(results: list[WorkflowResult]) -> list[dict]:
    """Tính mean / std / min / max trên các lượt chạy lặp cùng (pr_id, mode) để đo phương sai."""
    groups: dict[tuple[str, str], list[WorkflowResult]] = {}
    for r in results:
        groups.setdefault((r.pr_id, r.mode), []).append(r)

    stats: list[dict] = []
    for (pr_id, mode), items in sorted(groups.items()):
        if len(items) < 2:
            continue
        quals = [float(i.quality.get("composite_quality", 0.0)) for i in items]
        recs = [float(i.quality.get("defect_recall", 0.0)) for i in items]
        toks = [float(i.total_tokens) for i in items]

        def _ms(vals: list[float]) -> tuple[float, float]:
            mean = sum(vals) / len(vals)
            var = sum((x - mean) ** 2 for x in vals) / len(vals)
            return round(mean, 2), round(math.sqrt(var), 2)

        q_mean, q_std = _ms(quals)
        r_mean, r_std = _ms(recs)
        t_mean, t_std = _ms(toks)
        stats.append(
            {
                "pr_id": pr_id,
                "mode": mode,
                "trials": len(items),
                "quality_mean": q_mean,
                "quality_std": q_std,
                "quality_min": round(min(quals), 1),
                "quality_max": round(max(quals), 1),
                "recall_mean": r_mean,
                "recall_std": r_std,
                "tokens_mean": t_mean,
                "tokens_std": t_std,
            }
        )
    return stats
