"""R02 Groundedness Evaluation — Đánh giá tách riêng Retrieval & Generation.

Chỉ số truy xuất (retrieval):
- `recall@k`
- `precision@k`
- `MRR` (Mean Reciprocal Rank)
- `hit_rate@k`
- `retrieval_abstention_rate` (tỷ lệ chặn đúng câu ngoài phạm vi ngay tại tầng retrieval)

Chỉ số trả lời (generation):
- `citation_accuracy` (tỷ lệ mã `[chunk_id]` hợp lệ thuộc top-k đã truy xuất)
- `gold_citation_recall` (tỷ lệ chunk gold xuất hiện trong trích dẫn của câu trả lời)
- `literal_groundedness_pass_rate` (bộ chấm xác định từ R01 `verify_answer`)
- `faithfulness_score` (LLM-as-judge tách biệt prompt/vai trò để bắt lỗi đảo nghĩa / bịa ngữ nghĩa)
- `answer_relevance_score` (từ LLM-as-judge)
- `abstention_rate` (trên tập unanswerable) & `false_abstention_rate` (trên tập answerable)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import sys

R01_DIR = Path(__file__).resolve().parent.parent / "R01-retrieval-pipeline"
if str(R01_DIR) not in sys.path:
    sys.path.insert(0, str(R01_DIR))

from pipeline import ABSTAIN_TEXT, RetrievalHit, RetrievalIndex, extract_citations, verify_answer  # noqa: E402


@dataclass(frozen=True)
class RetrievalItemMetrics:
    item_id: str
    item_type: str
    retrieved_ids: list[str]
    relevant_ids: list[str]
    recall_at_k: float | None
    precision_at_k: float | None
    reciprocal_rank: float | None
    hit_at_k: bool | None
    abstained_at_retrieval: bool | None


def score_retrieval_item(
    item: dict[str, Any],
    retrieved_ids: list[str],
) -> RetrievalItemMetrics:
    """Tính metric retrieval cho 1 câu hỏi (tách riêng answerable vs unanswerable)."""
    relevant = list(item.get("relevant_chunk_ids") or [])
    if item["type"] == "unanswerable":
        return RetrievalItemMetrics(
            item_id=item["id"],
            item_type="unanswerable",
            retrieved_ids=retrieved_ids,
            relevant_ids=[],
            recall_at_k=None,
            precision_at_k=None,
            reciprocal_rank=None,
            hit_at_k=None,
            abstained_at_retrieval=(len(retrieved_ids) == 0),
        )

    rel_set = set(relevant)
    hits = [cid for cid in retrieved_ids if cid in rel_set]
    recall = (len(hits) / len(rel_set)) if rel_set else 0.0
    precision = (len(hits) / len(retrieved_ids)) if retrieved_ids else 0.0
    rr = 0.0
    for rank, cid in enumerate(retrieved_ids, start=1):
        if cid in rel_set:
            rr = 1.0 / rank
            break
    return RetrievalItemMetrics(
        item_id=item["id"],
        item_type="answerable",
        retrieved_ids=retrieved_ids,
        relevant_ids=relevant,
        recall_at_k=round(recall, 4),
        precision_at_k=round(precision, 4),
        reciprocal_rank=round(rr, 4),
        hit_at_k=(len(hits) > 0),
        abstained_at_retrieval=(len(retrieved_ids) == 0),
    )


def aggregate_retrieval_metrics(rows: list[RetrievalItemMetrics]) -> dict[str, Any]:
    ans = [r for r in rows if r.item_type == "answerable"]
    unans = [r for r in rows if r.item_type == "unanswerable"]

    def avg(vals: list[float]) -> float:
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    return {
        "answerable_count": len(ans),
        "unanswerable_count": len(unans),
        "recall_at_k": avg([r.recall_at_k or 0.0 for r in ans]),
        "precision_at_k": avg([r.precision_at_k or 0.0 for r in ans]),
        "mrr": avg([r.reciprocal_rank or 0.0 for r in ans]),
        "hit_rate_at_k": avg([1.0 if r.hit_at_k else 0.0 for r in ans]),
        "false_abstention_at_retrieval": avg([1.0 if r.abstained_at_retrieval else 0.0 for r in ans]),
        "retrieval_abstention_rate": avg([1.0 if r.abstained_at_retrieval else 0.0 for r in unans]),
    }


def sweep_dense_thresholds(
    index: RetrievalIndex,
    items: list[dict[str, Any]],
    query_vectors: dict[str, list[float]] | None = None,
    *,
    k: int = 3,
    thresholds: list[float] | None = None,
) -> list[dict[str, Any]]:
    """Quét ngưỡng `dense_floor` để thấy trực tiếp đánh đổi Recall@k vs Abstention rate."""
    if thresholds is None:
        thresholds = [0.50, 0.54, 0.58, 0.60, 0.62, 0.65, 0.70]
    results: list[dict[str, Any]] = []

    class _CachedEmbedder:
        def __init__(self, base: Any, cache: dict[str, list[float]]) -> None:
            self._base = base
            self._cache = cache
            self.name = base.name
            self.dim = base.dim

        def embed(self, text: str) -> list[float]:
            if text in self._cache:
                return self._cache[text]
            return self._base.embed(text)

        def embed_batch(self, texts: list[str]) -> list[list[float]]:
            return [self.embed(t) for t in texts]

    orig_embedder = index.embedder
    if query_vectors is not None:
        index.embedder = _CachedEmbedder(orig_embedder, query_vectors)  # type: ignore[assignment]
    try:
        for th in thresholds:
            rows: list[RetrievalItemMetrics] = []
            for item in items:
                hits = index.search(
                    item["question"],
                    top_k=k,
                    filters=item.get("filters"),
                    min_dense_floor=th,
                    min_bm25_floor=999.0 if index.embedder_name.startswith("gemini-embedding") else 2.5,
                    min_rerank_score=0.0,
                )
                rows.append(score_retrieval_item(item, [h.chunk.chunk_id for h in hits]))
            agg = aggregate_retrieval_metrics(rows)
            results.append({"dense_threshold": th, **agg})
    finally:
        index.embedder = orig_embedder
    return results


def build_judge_prompt(
    question: str,
    answer: str,
    hits: list[RetrievalHit],
    expected_facts: list[str],
) -> str:
    """Prompt LLM-as-judge tách biệt với generator để bắt lỗi đảo nghĩa / bịa ngữ nghĩa."""
    chunks_text = "\n\n".join(
        f"[{h.chunk.chunk_id}]\n{h.chunk.raw_text}" for h in hits
    ) or "(Không có chunk nào được truy xuất.)"
    facts_text = "\n".join(f"- {f}" for f in expected_facts) or "(Không có — câu hỏi ngoài phạm vi.)"
    return (
        "Bạn là bộ chấm độc lập (strict RAG faithfulness judge).\n"
        "Nhiệm vụ: đánh giá CÂU TRẢ LỜI có hoàn toàn trung thực với các CHUNK NGUỒN hay không.\n"
        "CHÚ Ý ĐẶC BIỆT:\n"
        "- Kiểm tra lỗi ĐẢO NGƯỢC Ý NGHĨA (vd: nói 'dưới 60 phút' khi nguồn nói 'ít nhất 60 phút').\n"
        "- Kiểm tra số liệu, vai trò, lệnh CLI hoặc điều kiện không có trong chunk nguồn.\n"
        "- Nếu câu trả lời là từ chối ('Không tìm thấy trong tài liệu dự án.') khi nguồn không đủ đáp án -> faithfulness=1.0.\n"
        "Chỉ trả về DUY NHẤT một JSON object hợp lệ (không markdown):\n"
        '{"faithfulness": 0.0..1.0, "answer_relevance": 0.0..1.0, "has_unsupported_claim": true|false, "reason": "ngắn gọn bằng tiếng Việt"}\n\n'
        f"CÂU HỎI:\n{question}\n\n"
        f"CHUNK NGUỒN:\n{chunks_text}\n\n"
        f"Ý CHÍNH THAM CHIẾU (chỉ để chấm answer_relevance):\n{facts_text}\n\n"
        f"CÂU TRẢ LỜI CẦN CHẤM:\n{answer}"
    )


def parse_judge_json(raw: str) -> dict[str, Any]:
    cleaned = raw.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if m:
        cleaned = m.group(1)
    else:
        m2 = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if m2:
            cleaned = m2.group(0)
    data = json.loads(cleaned)
    return {
        "faithfulness": max(0.0, min(1.0, float(data["faithfulness"]))),
        "answer_relevance": max(0.0, min(1.0, float(data["answer_relevance"]))),
        "has_unsupported_claim": bool(data["has_unsupported_claim"]),
        "reason": str(data.get("reason", "")).strip(),
    }


def score_generation_item(
    item: dict[str, Any],
    answer: str,
    hits: list[RetrievalHit],
    *,
    judge: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Chấm tách biệt phần sinh câu trả lời (deterministic + optional LLM judge)."""
    is_unans = item["type"] == "unanswerable"
    det = verify_answer(answer, hits, expect_abstain=is_unans)
    cited = extract_citations(answer)
    allowed = {h.chunk.chunk_id for h in hits}
    valid_cites = [c for c in cited if c in allowed]
    citation_accuracy = (len(valid_cites) / len(cited)) if cited else (1.0 if det["is_abstain"] else 0.0)

    rel_set = set(item.get("relevant_chunk_ids") or [])
    gold_cite_recall = (len(set(valid_cites) & rel_set) / len(rel_set)) if rel_set else None

    result: dict[str, Any] = {
        "id": item["id"],
        "type": item["type"],
        "is_abstain": det["is_abstain"],
        "deterministic_passed": det["passed"],
        "deterministic_reason": det["reason"],
        "cited_ids": cited,
        "invalid_citations": det["invalid_citations"],
        "uncited_bullets": det["uncited_bullets"],
        "ungrounded_literals": det["ungrounded_literals"],
        "citation_accuracy": round(citation_accuracy, 4),
        "gold_citation_recall": round(gold_cite_recall, 4) if gold_cite_recall is not None else None,
        "faithfulness": judge["faithfulness"] if judge else None,
        "answer_relevance": judge["answer_relevance"] if judge else None,
        "has_unsupported_claim": judge["has_unsupported_claim"] if judge else None,
        "judge_reason": judge["reason"] if judge else None,
    }
    return result


def aggregate_generation_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ans = [r for r in rows if r["type"] == "answerable"]
    unans = [r for r in rows if r["type"] == "unanswerable"]

    def avg(vals: list[float]) -> float | None:
        return round(sum(vals) / len(vals), 4) if vals else None

    judge_faith = [r["faithfulness"] for r in ans if r["faithfulness"] is not None]
    judge_rel = [r["answer_relevance"] for r in ans if r["answer_relevance"] is not None]
    gold_rec = [r["gold_citation_recall"] for r in ans if r["gold_citation_recall"] is not None]

    return {
        "answerable_count": len(ans),
        "unanswerable_count": len(unans),
        "deterministic_pass_rate": avg([1.0 if r["deterministic_passed"] else 0.0 for r in rows]),
        "citation_accuracy": avg([r["citation_accuracy"] for r in ans]),
        "gold_citation_recall": avg(gold_rec),
        "faithfulness_mean": avg(judge_faith),
        "answer_relevance_mean": avg(judge_rel),
        "unsupported_claim_count": sum(1 for r in ans if r.get("has_unsupported_claim") is True),
        "abstention_rate": avg([1.0 if r["is_abstain"] else 0.0 for r in unans]),
        "false_abstention_rate": avg([1.0 if r["is_abstain"] else 0.0 for r in ans]),
    }
