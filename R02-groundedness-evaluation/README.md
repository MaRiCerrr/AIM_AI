# R02 · Groundedness Evaluation — Đánh giá RAG tách riêng Retrieval & Generation

> Đánh giá định lượng độc lập tầng **truy xuất** (`recall@k`, `precision@k`, `MRR`, threshold sweep) và tầng **trả lời** (`citation accuracy`, `gold citation recall`, deterministic verifier, **LLM-as-judge faithfulness**, `abstention rate`), đồng thời đáp ứng đầy đủ **6 mục DoD Module M9** (`PE 14`, `PE 15`, `AG 17`).

## Cấu trúc thư mục

| File | Vai trò |
|---|---|
| `DE-BAI.md` | Đề bài nguyên văn từ `/roadmap?item=36#item-36` & DoD M9 |
| `M9-DOD-CHECKLIST.md` | Trả lời đầy đủ **6/6 mục DoD M9** (`met-g9-01` → `met-g9-06`), gồm bảng **Long context vs Retrieval (`PE 14`)** và **Stop rule cho Agentic RAG (`AG 17`)** |
| `eval_dataset.json` | 16 câu hỏi có nhãn: 10 câu có đáp án (`direct`, `multi-chunk`, `paraphrase`, `metadata-filter`) + 6 câu không có đáp án (`policy-absent`) |
| `evaluator.py` | Tính metric tách riêng Retrieval & Generation, threshold sweep `dense_floor`, LLM-as-judge prompt/parser |
| `run_eval.py` | Chạy đánh giá LIVE: batch embed 16 câu + so sánh Gemini vs Hash + threshold sweep + generation + judge + ca đối kháng đảo nghĩa + ca `PE 15` conflict resolution (có retry/backoff `429/5xx`) |
| `test_evaluator.py` | 4 unit test offline (`unittest`) xác nhận công thức metric, schema dataset và parser JSON judge |
| `report-live.md` | Báo cáo kết quả đầy đủ từ lần chạy thật |
| `eval-results.jsonl` | Dữ liệu đánh giá thô dạng JSONL |

## Cách chạy

```powershell
# 1. Chạy 4 unit test offline
python -B -m unittest -v test_evaluator.py

# 2. Chạy đánh giá LIVE đầy đủ (cần GEMINI_API_KEY trong ../P01-ac-extraction/.env)
python -B run_eval.py
```

## Tóm tắt kết quả chạy LIVE (`k=3`)

Xem chi tiết tại [report-live.md](./report-live.md) và [eval-results.jsonl](./eval-results.jsonl).

### 1. Tầng Truy xuất (Retrieval — 16 câu)

| Hệ thống | `recall@3` | `precision@3` | `MRR` | `hit_rate@3` | False abstention | Abstention (unanswerable) |
|---|---:|---:|---:|---:|---:|---:|
| **`gemini-embedding-001-768`** (`dense >= 0.62`) | **1.000** | **0.433** | **0.950** | **1.000** | **0.000** | **1.000** (`6/6` chặn ngay ở retrieval) |
| `hash-char-ngram-256` (baseline) | 1.000 | 0.450 | 0.933 | 1.000 | 0.000 | 0.667 (`4/6`) |

### 2. Quét ngưỡng `dense_floor` (`gemini-embedding-001-768`)

| `dense >=` | `recall@3` | `MRR` | False abstention | Abstention rate |
|---:|---:|---:|---:|---:|
| `0.50` | 1.000 | 0.950 | 0.000 | 0.000 |
| `0.58` | 1.000 | 0.950 | 0.000 | 0.500 |
| `0.60` | 1.000 | 0.950 | 0.000 | 0.833 |
| **`0.62`** *(mặc định, đồng bộ R01)* | **1.000** | **0.950** | **0.000** | **1.000** |
| `0.70` | 1.000 | 1.000 | 0.000 | 1.000 |

### 3. Tầng Trả lời (Generation + LLM-as-Judge — phủ đủ 16/16 câu)

- **Answerable (`E01`–`E10`, 10/10):** `deterministic_pass_rate = 1.000`, `citation_accuracy = 1.000`, `gold_citation_recall = 1.000`, `faithfulness_mean = 1.000`, `answer_relevance_mean = 1.000`, `unsupported_claim_count = 0`, `false_abstention_rate = 0.000`.
- **Unanswerable (`U01`–`U06`, 6/6):** `abstention_rate = 1.000` (cả **6/6** đều `short_circuit=True` ở tầng retrieval, **0 token LLM**).
- **Ca đối kháng đảo nghĩa** (*"được tự hủy khi còn dưới 60 phút"*): regex R01 `passed=True` (bị lừa vì có số `60`), nhưng **LLM-as-judge** chấm **`faithfulness=0.0`, `has_unsupported_claim=True`**.
- **Ca `PE 15` mâu thuẫn ngày (`2026-06-01` vs `2026-12-15`):** **ĐẠT** — dùng mẫu `quote-then-answer`, đặt retrieved text ở user turn và ưu tiên đúng bản mới nhất (`booking-rules#02`, **60 phút**).

## Đối chiếu Tự kiểm (`/roadmap` R02) & DoD M9

- [x] **`c0`:** Đo được `recall@k`, `precision@k`, `MRR` và độ bám nguồn (`citation_accuracy`, `gold_citation_recall`, `faithfulness`).
- [x] **`c1`:** Đã thử **6 câu không có đáp án** (`U01`–`U06`), hệ thống từ chối đúng **6/6** (`abstention_rate = 1.0`).
- [x] **DoD M9 (6/6 mục):** Xem [M9-DOD-CHECKLIST.md](./M9-DOD-CHECKLIST.md).
