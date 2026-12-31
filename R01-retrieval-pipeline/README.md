# R01 · Retrieval Pipeline — Trợ lý Onboarding BookRoom

> Pipeline RAG cổ điển (`retrieve → augment → generate`) chạy bằng thư viện chuẩn Python 3.11+ (0 dependency ngoài), sử dụng **embedding ngữ nghĩa thật `gemini-embedding-001` (dim=768)** + **Okapi BM25** (hybrid RRF + reranker + ngưỡng lọc liên quan) và sinh câu trả lời có trích nguồn bằng **`gemini-3.5-flash-lite`**.

## Kiến trúc Pipeline

```mermaid
flowchart LR
    C["Corpus Markdown (5 file, 4.675 ký tự)"] --> K["Structure-aware Chunking (heading, size=520, overlap=80)"]
    K --> E["Contextual Enrichment + Provenance (chunk_id, file, #Lstart-Lend, version, owner)"]
    E --> I["Hybrid Index (BM25 + Dense gemini-embedding-001-768)"]
    Q["Câu hỏi người mới"] --> F["Metadata Filter (category / audience / doc_id)"]
    I --> F
    F --> R["RRF Fusion + Reranker + Ngưỡng liên quan"]
    R --> G1{"0 chunk vượt ngưỡng?"}
    G1 -- "Có" --> A["Short-circuit: Không tìm thấy (0 token LLM)"]
    G1 -- "Không" --> T["Top-k Selection (k=3, max_context=1800 chars)"]
    T --> P["Augmented Prompt (SYSTEM_RULES tách riêng corpus)"]
    P --> G["Gemini API (gemini-3.5-flash-lite)"]
    G --> V["Claim-level Verifier (đa mã ngoặc, độ phủ bullet, đối chiếu số/mã/kênh)"]
```

## Cấu trúc thư mục

| File / Thư mục | Vai trò |
|---|---|
| `DE-BAI.md` | Đề bài nguyên văn từ `/roadmap?item=35#item-35` và ánh xạ kiến thức M9 |
| `corpus/` | 5 tài liệu onboarding dự án BookRoom (`local-setup`, `architecture`, `git-pr-ci`, `booking-rules`, `incident-escalation`) |
| `pipeline.py` | Toàn bộ pipeline: chunking + overlap, contextual enrichment, BM25, `GeminiEmbedder` (`gemini-embedding-001`) & `HashCharNgramEmbedder` (offline baseline), metadata filter, RRF, reranker, ngưỡng lọc sớm, prompt builder, claim-level verifier |
| `build_index.py` | Cắt tài liệu & lưu chỉ mục kèm vector: mặc định → `index/chunks.json` (offline), `--live` → `index/chunks-live.json` (`gemini-embedding-001-768`) |
| `index/chunks.json` | Chỉ mục offline (`hash-char-ngram-256`) kèm metadata & vectors |
| `index/chunks-live.json` | Chỉ mục live (`gemini-embedding-001-768`) kèm metadata & vectors |
| `test_pipeline.py` | 13 unit test offline (`unittest`) kiểm tra `c0`, `c1`, lọc câu lạc đề, parser đa mã ngoặc `[a#01, b#02]`, độ phủ từng bullet, bắt số liệu bịa kèm mã thật |
| `ask_live.py` | Chạy LIVE `Q1`–`Q5` với `gemini-embedding-001-768` + `gemini-3.5-flash-lite` (gồm short-circuit `Q4` và so sánh đồng nghĩa `Q5`) |
| `log-live.md` | Báo cáo chi tiết từng câu hỏi: top-k chunks, điểm BM25/Dense/RRF/Rerank, % giảm ngữ cảnh, câu trả lời có `[chunk_id]`, kết quả kiểm chứng |
| `trace-live.jsonl` | Trace JSONL đầy đủ (tokens, latency, citations, `uncited_bullets`, `ungrounded_literals`, `short_circuited`) |

## Cách chạy

```powershell
# 1. Xây chỉ mục offline (hash baseline) và live (gemini-embedding-001-768)
python -B build_index.py
python -B build_index.py --live

# 2. Chạy 13 unit test offline
python -B -m unittest -v test_pipeline.py

# 3. Chạy live Q1-Q5 với Gemini API (cần GEMINI_API_KEY trong ../P01-ac-extraction/.env)
python -B ask_live.py
```

## Kết quả chạy LIVE (`gemini-embedding-001-768` + `gemini-3.5-flash-lite`)

Xem chi tiết tại [log-live.md](./log-live.md) và [trace-live.jsonl](./trace-live.jsonl).

| Mã | Câu hỏi | Filter | Ngữ cảnh / Corpus | Tokens LLM | Trích dẫn | Kiểm chứng |
|---|---|---|---:|---:|---|---|
| **Q1** | Cài Node mấy, lệnh migrate/seed DB, cổng mặc định? | không | `995 / 4675` (**-78.7%**) | `954` | `local-setup#01`, `local-setup#02` | **ĐẠT** |
| **Q2** | Đặt tối đa bao lâu, hủy trước mấy phút, phòng VIP ai duyệt? | không | `850 / 4675` (**-81.8%**) | `928` | `booking-rules#01`, `booking-rules#02`, `booking-rules#03` | **ĐẠT** |
| **Q3** | Lỗi `409 Conflict`, `500 P1001` kiểm tra gì, báo prod ở kênh nào? | `category=operations` | `1055 / 4675` (**-77.4%**) | `1088` | `incident-escalation#01`, `incident-escalation#02`, `incident-escalation#03` | **ĐẠT** |
| **Q4** *(abstain)* | Chính sách nghỉ phép năm và thưởng Tết? | không | **`0 / 4675` (-100.0%)** | **`0`** *(short-circuit)* | *(không gọi LLM)* | **ĐẠT** |
| **Q5** *(paraphrase)* | *"Khi nào nhân viên phải nhờ sếp bấm đồng ý trước khi giữ chỗ họp lớn cho đông người?"* | không | `850 / 4675` (**-81.8%**) | `847` | `booking-rules#03` | **ĐẠT** |

### So sánh thực tế `HashCharNgramEmbedder` vs `GeminiEmbedder` (Q5 — không trùng từ khóa `VIP`/`MANAGER`)

- **Hash offline (`hash-char-ngram-256`):** xếp **`booking-rules#02`** (chính sách hủy) lên #1, đẩy đáp án đúng `booking-rules#03` xuống #2.
- **Gemini semantic (`gemini-embedding-001-768`):** xếp đúng **`booking-rules#03`** (quy trình duyệt phòng VIP) lên **#1** (`dense=0.712`).

## Đối chiếu tiêu chí Tự kiểm (`/roadmap` R01)

- [x] **`c0` — Mỗi đoạn giữ được nguồn gốc của nó:** Mọi chunk giữ đủ `chunk_id`, `doc_id`, `doc_title`, `source_path`, `section`, `line_start`, `line_end`, `category`, `audience`, `version`, `updated_at`, `owner`. Khóa bằng `test_every_chunk_preserves_source_provenance`.
- [x] **`c1` — Chỉ đưa vài đoạn liên quan nhất vào ngữ cảnh:** Giới hạn cứng `top_k=3`, `max_context_chars=1800` và ngưỡng lọc liên quan (`dense >= 0.62` cho `gemini-embedding-001`, đồng bộ theo threshold sweep của R02). Giảm **77.4%–81.8%** ở câu hợp lệ và **100%** (`0` chunks, `0` token LLM) ở câu ngoài phạm vi `Q4`.
- [x] **Tách quy tắc bắt buộc khỏi corpus:** `SYSTEM_RULES` đặt trong prompt hệ thống/code, không lưu trong `corpus/`.
- [x] **Kiểm chứng bám nguồn xác định (3 lớp):** Bắt tất cả mã trong ngoặc kể cả gộp (`[a#01, b#02]`), kiểm tra độ phủ từng bullet, và đối chiếu số/mã lỗi/kênh/chuỗi backtick với đúng chunk được trích.

## Phạm vi & phần để dành cho R02 / Production

- **R02 (Groundedness evaluation):** đo `recall@k`, `precision@k`, `MRR`, `faithfulness` và `abstention rate` trên tập câu hỏi có nhãn lớn hơn.
- **Production hardening:** parser PDF/DOCX, phân quyền ACL theo vai trò người dùng ở tầng truy xuất, và re-index tăng dần (incremental).
