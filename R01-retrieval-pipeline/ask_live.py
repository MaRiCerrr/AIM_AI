"""Chạy LIVE R01 Retrieval Pipeline với embedding ngữ nghĩa thật (`gemini-embedding-001`) + `gemini-3.5-flash-lite`.

Bao gồm:
- Q1–Q3: 3 câu hỏi onboarding chính có trích nguồn (Q3 dùng metadata filter `category=operations`).
- Q4: câu hỏi ngoài phạm vi → bị chặn ngay ở bước retrieval (`0 chunks`, không tốn token gửi chunk rác).
- Q5: câu hỏi diễn đạt đồng nghĩa (không trùng từ khóa `VIP`/`MANAGER`) → so sánh trực tiếp
  Hash vector offline vs `gemini-embedding-001` thật.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

from pipeline import (
    ABSTAIN_TEXT,
    GeminiEmbedder,
    RetrievalIndex,
    build_augmented_prompt,
    verify_answer,
)

HERE = Path(__file__).parent
ENV_PATH = HERE.parent / "P01-ac-extraction" / ".env"
LIVE_INDEX_PATH = HERE / "index" / "chunks-live.json"
HASH_INDEX_PATH = HERE / "index" / "chunks.json"
TRACE_PATH = HERE / "trace-live.jsonl"
LOG_PATH = HERE / "log-live.md"

API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.5-flash-lite"

QUERIES = [
    {
        "id": "Q1",
        "title": "Cài đặt môi trường local lần đầu",
        "question": "Người mới vào dự án cần cài Node phiên bản mấy, chạy lệnh gì để migrate và seed database, và ứng dụng mở ở cổng nào?",
        "top_k": 3,
        "filters": None,
        "expect_abstain": False,
    },
    {
        "id": "Q2",
        "title": "Quy tắc đặt, hủy và duyệt phòng VIP",
        "question": "Nhân viên đặt phòng họp được đặt tối đa bao lâu, hủy trước giờ họp ít nhất mấy phút, và phòng VIP cần ai duyệt trong bao lâu?",
        "top_k": 3,
        "filters": None,
        "expect_abstain": False,
    },
    {
        "id": "Q3",
        "title": "Xử lý lỗi API & leo thang sự cố (có metadata filter)",
        "question": "Khi gọi API bị lỗi 409 Conflict hoặc 500 P1001 thì kiểm tra gì, và nếu sự cố ảnh hưởng production thì báo ở kênh nào?",
        "top_k": 3,
        "filters": {"category": "operations"},
        "expect_abstain": False,
    },
    {
        "id": "Q4",
        "title": "Kiểm chứng ngoài phạm vi (bị chặn ngay ở bước retrieval)",
        "question": "Chính sách nghỉ phép năm và mức thưởng Tết của công ty là bao nhiêu?",
        "top_k": 3,
        "filters": None,
        "expect_abstain": True,
    },
    {
        "id": "Q5",
        "title": "Câu hỏi đồng nghĩa không trùng từ khóa (so sánh hash vs Gemini embedding)",
        "question": "Khi nào nhân viên phải nhờ sếp bấm đồng ý trước khi giữ chỗ họp lớn cho đông người?",
        "top_k": 3,
        "filters": None,
        "expect_abstain": False,
        "compare_hash": True,
    },
]


def load_api_key() -> str:
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        k, _, v = line.partition("=")
        if k.strip() == "GEMINI_API_KEY" and v.strip():
            return v.strip().strip("\"'")
    raise RuntimeError("Không tìm thấy GEMINI_API_KEY trong ../P01-ac-extraction/.env")


def call_gemini(api_key: str, prompt: str) -> tuple[str, int]:
    payload = json.dumps({"model": MODEL, "input": prompt}).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = ""
    for step in data.get("steps") or []:
        if isinstance(step, dict) and step.get("type") == "model_output":
            for c in step.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "text":
                    text += str(c.get("text", ""))
    if not text:
        for item in data.get("outputs") or []:
            if isinstance(item, dict) and item.get("type") == "text":
                text += str(item.get("text", ""))
    usage = data.get("usage") or {}
    total_tokens = int(
        usage.get("total_tokens")
        or (usage.get("input_tokens", 0) + usage.get("output_tokens", 0))
    )
    return text.strip(), total_tokens


def main() -> None:
    api_key = load_api_key()
    embedder = GeminiEmbedder(api_key, model="gemini-embedding-001", dim=768)
    live_index = RetrievalIndex.load(LIVE_INDEX_PATH, embedder=embedder)
    hash_index = RetrievalIndex.load(HASH_INDEX_PATH)

    traces: list[dict] = []
    md_lines: list[str] = [
        "# Log chạy LIVE — R01 Retrieval Pipeline (bản hoàn chỉnh)",
        "",
        f"- **Model sinh câu trả lời:** `{MODEL}`",
        f"- **Embedder chính:** `{live_index.embedder_name}` (hybrid BM25 + dense semantic + RRF + reranker + ngưỡng lọc)",
        f"- **Baseline offline (so sánh ở Q5):** `{hash_index.embedder_name}`",
        f"- **Corpus:** `{len(live_index.chunks)}` chunks / `{live_index.total_corpus_chars}` ký tự",
        f"- **Ngưỡng lọc mặc định (`{live_index.embedder_name}`):** `bm25 >= {live_index.default_thresholds()[0]}` hoặc `dense >= {live_index.default_thresholds()[1]}`",
        "",
    ]

    last_call = 0.0
    for q in QUERIES:
        t0 = time.monotonic()
        hits = live_index.search(q["question"], top_k=q["top_k"], filters=q["filters"])
        context_chars = sum(h.chunk.char_count for h in hits)
        reduction_pct = round((1.0 - context_chars / live_index.total_corpus_chars) * 100.0, 1)

        if not hits and q["expect_abstain"]:
            # Short-circuit: không cần tốn token LLM khi retriever đã chặn ở ngưỡng liên quan!
            answer = ABSTAIN_TEXT
            tokens = 0
            short_circuited = True
        else:
            wait = 4.5 - (time.monotonic() - last_call)
            if last_call > 0 and wait > 0:
                time.sleep(wait)
            prompt = build_augmented_prompt(q["question"], hits)
            answer, tokens = call_gemini(api_key, prompt)
            last_call = time.monotonic()
            short_circuited = False

        latency_ms = int((time.monotonic() - t0) * 1000)
        check = verify_answer(answer, hits, expect_abstain=q["expect_abstain"])

        hash_comparison = None
        if q.get("compare_hash"):
            hash_hits = hash_index.search(q["question"], top_k=q["top_k"])
            hash_comparison = [
                {"chunk_id": h.chunk.chunk_id, "bm25": h.bm25_score, "dense": h.dense_score, "rerank": h.rerank_score}
                for h in hash_hits
            ]

        record = {
            "id": q["id"],
            "title": q["title"],
            "question": q["question"],
            "filters": q["filters"],
            "top_k": q["top_k"],
            "short_circuited": short_circuited,
            "retrieved": [
                {
                    "chunk_id": h.chunk.chunk_id,
                    "source": f"{h.chunk.source_path}#L{h.chunk.line_start}-L{h.chunk.line_end}",
                    "section": h.chunk.section,
                    "bm25": h.bm25_score,
                    "dense": h.dense_score,
                    "rrf": h.rrf_score,
                    "rerank": h.rerank_score,
                    "reasons": h.reasons,
                }
                for h in hits
            ],
            "context_chars": context_chars,
            "corpus_chars": live_index.total_corpus_chars,
            "reduction_pct": reduction_pct,
            "answer": answer,
            "verification": check,
            "hash_comparison": hash_comparison,
            "embedder": live_index.embedder_name,
            "model": MODEL if not short_circuited else "short-circuit (no LLM call)",
            "tokens": tokens,
            "latency_ms": latency_ms,
        }
        traces.append(record)

        print(
            f"[{q['id']}] passed={check['passed']} | hits={len(hits)} | cited={check['cited_ids']} "
            f"| context={context_chars}/{live_index.total_corpus_chars} ({reduction_pct}% nhỏ hơn) "
            f"| tokens={tokens} | short_circuit={short_circuited} | latency={latency_ms}ms"
        )
        if not check["passed"]:
            print(f"    REASON: {check['reason']}")
        if hash_comparison is not None:
            print(f"    HASH top-k: {[x['chunk_id'] for x in hash_comparison]}")
            print(f"    GEMINI top-k: {[h.chunk.chunk_id for h in hits]}")

        md_lines.extend([
            f"## {q['id']} · {q['title']}",
            "",
            f"- **Câu hỏi:** {q['question']}",
            f"- **Metadata filter:** `{json.dumps(q['filters'], ensure_ascii=False) if q['filters'] else 'không'}`",
            f"- **Ngữ cảnh đưa vào model:** `{len(hits)}` chunks / `{context_chars}` ký tự (giảm **{reduction_pct}%** so với `{live_index.total_corpus_chars}` ký tự toàn bộ corpus)",
            f"- **Tokens LLM:** `{tokens}` ({'short-circuit không gọi LLM' if short_circuited else MODEL}) | **Độ trễ:** `{latency_ms} ms`",
            "",
            "### Các đoạn đã truy xuất (top-k)",
            "",
        ])
        if not hits:
            md_lines.append("*(0 chunks vượt ngưỡng liên quan — chặn ngay tại bước retrieval.)*")
        else:
            md_lines.extend([
                "| # | `chunk_id` | Nguồn (file & dòng) | BM25 | Dense | RRF | Rerank |",
                "|---:|---|---|---:|---:|---:|---:|",
            ])
            for i, h in enumerate(hits, start=1):
                src = f"`{h.chunk.source_path}#L{h.chunk.line_start}-L{h.chunk.line_end}`"
                md_lines.append(
                    f"| {i} | `{h.chunk.chunk_id}` | {src} | {h.bm25_score:.2f} | {h.dense_score:.3f} | {h.rrf_score:.5f} | {h.rerank_score:.3f} |"
                )

        if hash_comparison is not None:
            md_lines.extend([
                "",
                "### So sánh với baseline offline (`hash-char-ngram-256`)",
                "",
                f"- **Hash offline top-k:** `{[x['chunk_id'] for x in hash_comparison] or '0 chunks'}`",
                f"- **Gemini semantic top-k:** `{[h.chunk.chunk_id for h in hits]}`",
            ])

        status = "ĐẠT" if check["passed"] else "KHÔNG ĐẠT"
        md_lines.extend([
            "",
            "### Câu trả lời có trích nguồn",
            "",
            f"> {answer.replace(chr(10), chr(10) + '> ')}",
            "",
            f"- **Kiểm chứng xác định:** **{status}** — {check['reason']}",
            f"- **Mã trích dẫn hợp lệ:** `{check['cited_ids']}` | **Mã sai/bịa:** `{check['invalid_citations']}`",
            f"- **Bullet thiếu trích dẫn:** `{check['uncited_bullets']}` | **Số/mã không khớp nguồn:** `{check['ungrounded_literals']}`",
            "",
        ])

    TRACE_PATH.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in traces) + "\n",
        encoding="utf-8",
    )
    LOG_PATH.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"\nĐã lưu {TRACE_PATH.name} và {LOG_PATH.name}.")


if __name__ == "__main__":
    main()
