# Đề bài · R02 — Groundedness evaluation

> Nguồn yêu cầu: `https://aim-training-tan.vercel.app/roadmap?item=36#item-36` (Module M9 · RAG)
> DoD M9: `https://aim-training-tan.vercel.app/dod?m=m9` (6 mục: 4 mục nền tảng + `PE 15` + `PE 14`/`AG 17`)

## Yêu cầu gốc (`/roadmap`)
- **Mô tả:** Đánh giá riêng phần truy xuất và phần trả lời.
- **Cần nộp:** Link bộ câu hỏi đánh giá và bảng điểm `recall@k`, độ bám nguồn.
- **Tự kiểm trước khi nộp:**
  - `c0`: Đo được `recall@k` và độ bám nguồn của câu trả lời
  - `c1`: Có thử câu hỏi không có đáp án, hệ thống biết nói không tìm thấy

## Kiến thức cốt lõi áp dụng (M9 · R02 + DoD M9)
- **Retrieval metrics:** `recall@k`, `precision@k`, `MRR`, `hit_rate@k`, `retrieval_abstention_rate`, kèm **threshold sweep** (`dense >= 0.50 .. 0.70`).
- **Generation metrics:** `citation_accuracy`, `gold_citation_recall`, `literal_groundedness_pass_rate` (deterministic R01), `faithfulness` & `answer_relevance` (LLM-as-judge độc lập), `abstention_rate` & `false_abstention_rate`.
- **Case study:** Abstain when policy is absent (6 câu ngoài phạm vi `U01`–`U06`).
- **Khắc phục hạn chế R01:** thêm kiểm thử **đối kháng đảo nghĩa** (`"dưới 60 phút"` thay vì `"ít nhất 60 phút"`) để chứng minh LLM-as-judge bắt được lỗi ngữ nghĩa mà regex không bắt được.
- **DoD M9 mục 5 (`PE 15`):** Grounded RAG prompt với `id`, `title`, `date`, mẫu `quote-then-answer`, exact not-found wording, retrieved text trong **user turn**, và quy tắc `"prefer the most recent"` khi chunk mâu thuẫn.
- **DoD M9 mục 6 (`PE 14`, `AG 17`):** lập luận chọn **long context vs retrieval** (kích thước corpus, độ trễ, bề mặt prompt injection) và quy tắc dừng cho **agentic RAG**.
