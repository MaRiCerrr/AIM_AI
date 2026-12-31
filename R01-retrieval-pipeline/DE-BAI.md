# Đề bài · R01 — Retrieval pipeline

> Nguồn yêu cầu: `https://aim-training-tan.vercel.app/roadmap?item=35#item-35` (Module M9 · RAG)

## Yêu cầu gốc
- **Mô tả:** Cắt tài liệu, đánh chỉ mục, truy xuất và trả lời có trích nguồn. Bài mẫu: trợ lý cho người mới vào dự án.
- **Cần nộp:** Link repo pipeline, kèm 3 câu trả lời có trích nguồn.
- **Tự kiểm trước khi nộp:**
  - `c0`: Mỗi đoạn giữ được nguồn gốc của nó
  - `c1`: Chỉ đưa vài đoạn liên quan nhất vào ngữ cảnh

## Kiến thức cốt lõi áp dụng (M9 · R01)
- **Concept:** Grounded generation — bằng chứng truy xuất được đưa vào ngữ cảnh để model trả lời có căn cứ.
- **Case study:** Onboarding knowledge assistant (**Trợ lý onboarding cho dự án BookRoom**).
- **Best practice:** Bảo toàn nguồn gốc của từng đoạn (`source provenance`).
- **Kỹ thuật lõi trong pipeline:**
  1. **Chunking có nhận biết cấu trúc** (Markdown heading `#`/`##`/`###`, `max_chars=520`, `overlap_chars=80`).
  2. **Contextual chunk enrichment** (gắn `[tiêu đề | mục | loại | ngày cập nhật]` vào văn bản lập chỉ mục, giữ nguyên `raw_text`).
  3. **Hybrid search:** Okapi BM25 (keyword) + Dense vector (cosine similarity) gộp bằng **Reciprocal Rank Fusion (RRF)**.
  4. **Metadata filtering** (`category`, `audience`, `doc_id`).
  5. **Reranking đa tín hiệu** (RRF + độ phủ token + khớp tiêu đề mục + khớp cụm từ chính xác).
  6. **Top-k selection** (`top_k=3`) và giới hạn ngân sách ký tự ngữ cảnh (`max_context_chars=1800`).
  7. **Quy tắc bắt buộc tách khỏi corpus** (đặt trong `SYSTEM_RULES`, không nhồi vào tài liệu truy xuất) + **kiểm chứng trích nguồn xác định** (`verify_answer`).

## Bài toán & 4 câu hỏi chạy thật
- **Corpus:** 5 tài liệu onboarding nội bộ BookRoom (`corpus/01-local-setup.md` … `05-incident-and-escalation.md`).
- **3 câu hỏi chính có trích nguồn:**
  - **Q1:** Cài đặt môi trường local lần đầu (Node, migrate, seed, cổng mặc định).
  - **Q2:** Quy tắc đặt, hủy và duyệt phòng VIP.
  - **Q3:** Xử lý lỗi `409 Conflict`, `500 P1001` và kênh báo sự cố production (có `filters={"category": "operations"}`).
- **1 câu kiểm chứng ngoài phạm vi (short-circuit ở tầng retrieval):**
  - **Q4:** Chính sách nghỉ phép năm & thưởng Tết → chặn ngay khi `0 chunk` vượt ngưỡng (`dense >= 0.60`), trả `"Không tìm thấy trong tài liệu dự án."` với `0 token LLM`.
- **1 câu diễn đạt đồng nghĩa không trùng từ khóa (so sánh Hash vs Gemini embedding):**
  - **Q5:** *"Khi nào nhân viên phải nhờ sếp bấm đồng ý trước khi giữ chỗ họp lớn cho đông người?"* → chứng minh `gemini-embedding-001-768` xếp đúng `booking-rules#03` lên **#1**.
