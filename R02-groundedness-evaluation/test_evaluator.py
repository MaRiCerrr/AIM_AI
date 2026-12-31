"""Bộ kiểm thử offline xác định (unittest) cho R02 Groundedness Evaluation."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from evaluator import (
    aggregate_generation_metrics,
    aggregate_retrieval_metrics,
    parse_judge_json,
    score_generation_item,
    score_retrieval_item,
)
from pipeline import ABSTAIN_TEXT, RetrievalIndex

HERE = Path(__file__).parent
R01_INDEX_PATH = HERE.parent / "R01-retrieval-pipeline" / "index" / "chunks.json"
DATASET_PATH = HERE / "eval_dataset.json"


class TestR02Evaluator(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        cls.index = RetrievalIndex.load(R01_INDEX_PATH)

    def test_dataset_schema_and_coverage(self) -> None:
        items = self.dataset["items"]
        ans = [x for x in items if x["type"] == "answerable"]
        unans = [x for x in items if x["type"] == "unanswerable"]
        self.assertGreaterEqual(len(ans), 10)
        self.assertGreaterEqual(len(unans), 5)
        valid_ids = {c.chunk_id for c in self.index.chunks}
        for item in ans:
            self.assertTrue(item["relevant_chunk_ids"])
            for cid in item["relevant_chunk_ids"]:
                self.assertIn(cid, valid_ids, f"Gold chunk không tồn tại: {cid}")
        for item in unans:
            self.assertEqual(item["relevant_chunk_ids"], [])

    def test_retrieval_metrics_math(self) -> None:
        item = {"id": "E02", "type": "answerable", "relevant_chunk_ids": ["a#01", "a#02"]}
        m = score_retrieval_item(item, ["x#01", "a#02", "a#01"])
        self.assertAlmostEqual(m.recall_at_k, 1.0)
        self.assertAlmostEqual(m.precision_at_k, round(2 / 3, 4))
        self.assertAlmostEqual(m.reciprocal_rank, 0.5)
        self.assertTrue(m.hit_at_k)

        u = {"id": "U01", "type": "unanswerable", "relevant_chunk_ids": []}
        um_ok = score_retrieval_item(u, [])
        um_bad = score_retrieval_item(u, ["a#01"])
        self.assertTrue(um_ok.abstained_at_retrieval)
        self.assertFalse(um_bad.abstained_at_retrieval)

        agg = aggregate_retrieval_metrics([m, um_ok, um_bad])
        self.assertAlmostEqual(agg["recall_at_k"], 1.0)
        self.assertAlmostEqual(agg["mrr"], 0.5)
        self.assertAlmostEqual(agg["retrieval_abstention_rate"], 0.5)

    def test_generation_metrics_and_abstention(self) -> None:
        hits = self.index.search("phòng VIP cần quản lý duyệt", top_k=3)
        item = {"id": "E09", "type": "answerable", "relevant_chunk_ids": ["booking-rules#03"]}
        ok_row = score_generation_item(
            item,
            "- Phòng VIP cần `MANAGER` duyệt trong 4 giờ [booking-rules#03].",
            hits,
            judge={"faithfulness": 1.0, "answer_relevance": 1.0, "has_unsupported_claim": False, "reason": "Đúng nguồn"},
        )
        self.assertTrue(ok_row["deterministic_passed"])
        self.assertAlmostEqual(ok_row["citation_accuracy"], 1.0)
        self.assertAlmostEqual(ok_row["gold_citation_recall"], 1.0)

        u_item = {"id": "U01", "type": "unanswerable", "relevant_chunk_ids": []}
        u_ok = score_generation_item(u_item, ABSTAIN_TEXT, [])
        u_bad = score_generation_item(u_item, "Nghỉ phép 12 ngày/năm.", [])
        self.assertTrue(u_ok["is_abstain"])
        self.assertFalse(u_bad["is_abstain"])

        agg = aggregate_generation_metrics([ok_row, u_ok, u_bad])
        self.assertAlmostEqual(agg["abstention_rate"], 0.5)
        self.assertAlmostEqual(agg["false_abstention_rate"], 0.0)
        self.assertAlmostEqual(agg["faithfulness_mean"], 1.0)

    def test_parse_judge_json_strips_markdown(self) -> None:
        raw = '```json\n{"faithfulness": 0.0, "answer_relevance": 0.5, "has_unsupported_claim": true, "reason": "Đảo nghĩa ít nhất 60 phút thành dưới 60 phút"}\n```'
        parsed = parse_judge_json(raw)
        self.assertEqual(parsed["faithfulness"], 0.0)
        self.assertTrue(parsed["has_unsupported_claim"])
        self.assertIn("Đảo nghĩa", parsed["reason"])


if __name__ == "__main__":
    unittest.main()
