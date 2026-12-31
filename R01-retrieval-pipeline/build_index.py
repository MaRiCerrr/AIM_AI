"""Xây chỉ mục Hybrid (BM25 + Dense Vector) từ corpus/.

- Mặc định (offline): dùng `HashCharNgramEmbedder(dim=256)` → lưu `index/chunks.json`
- Chế độ `--live`: dùng `GeminiEmbedder("gemini-embedding-001", dim=768)` → lưu `index/chunks-live.json`
"""

from __future__ import annotations

import argparse
from pathlib import Path

from pipeline import GeminiEmbedder, RetrievalIndex

HERE = Path(__file__).parent
CORPUS_DIR = HERE / "corpus"
ENV_PATH = HERE.parent / "P01-ac-extraction" / ".env"


def load_api_key() -> str:
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        k, _, v = line.partition("=")
        if k.strip() == "GEMINI_API_KEY" and v.strip():
            return v.strip().strip("\"'")
    raise RuntimeError("Không tìm thấy GEMINI_API_KEY trong ../P01-ac-extraction/.env")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Dùng GeminiEmbedder (gemini-embedding-001, dim=768)")
    args = parser.parse_args()

    if args.live:
        embedder = GeminiEmbedder(load_api_key(), model="gemini-embedding-001", dim=768)
        out_path = HERE / "index" / "chunks-live.json"
    else:
        embedder = None
        out_path = HERE / "index" / "chunks.json"

    index = RetrievalIndex.from_corpus_dir(CORPUS_DIR, max_chars=520, overlap_chars=80, embedder=embedder)
    index.save(out_path, include_vectors=True)

    print(f"Đã lập chỉ mục: {len(index.chunks)} chunks từ {CORPUS_DIR.name}/")
    print(f"Tổng dung lượng corpus: {index.total_corpus_chars} ký tự")
    print(f"Embedder: {index.embedder_name} (dim={len(index.vectors[0])})")
    print(f"Lưu chỉ mục tại: {out_path.relative_to(HERE)}\n")
    for c in index.chunks:
        print(
            f"- {c.chunk_id:<24} | {c.source_path}#L{c.line_start}-L{c.line_end:<3} "
            f"| {c.category:<12} | {c.char_count:>3} chars | {c.section}"
        )


if __name__ == "__main__":
    main()
