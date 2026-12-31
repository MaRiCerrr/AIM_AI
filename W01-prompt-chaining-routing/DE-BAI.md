# Đề bài W01 — Prompt chaining & routing

## 1. Yêu cầu gốc từ lộ trình AIM (`/roadmap?item=30#item-30`)
- **Module:** M7 · Workflow (`Workflow & RAG`)
- **Mô tả:** Quy trình đi theo các bước định sẵn, có kiểm tra giữa bước. Bài mẫu: phân loại ticket rồi sinh test.
- **Cần nộp:** Link workflow, kèm log một lần dừng đúng ở bước giữa.
- **Tiêu chí (`c0`, `c1`):**
  - `c0`: Output sai ở bước giữa thì dừng ngay.
  - `c1`: Router có nhánh dự phòng cho trường hợp không chắc.

## 2. Tiêu chí DoD M7 mục 1 (`/dod?m=m7`, `met-g7-01`)
> `Builds a chained / routed workflow with gate checks and an escalate route (W01).`

## 3. Kiến thức gốc & Evaluation Gateway áp dụng (`m7-workflow.html`)
- **Predetermined execution:** Đồ thị acyclic cố định gồm các bước tường minh:
  `input_gate -> classify -> gate_1_classification -> route -> generate_tests -> gate_2_tests`.
- **Programmatic gate checks (fail fast):**
  - `Gate 0 (input_gate)`: Kiểm tra đủ `id`, `title`, `body` và giới hạn độ dài trước khi gọi LLM.
  - `Gate 1 (gate_1_classification)`: Kiểm tra schema JSON, `category` thuộc tập cho phép, `priority` (`P0..P3`), `confidence` trong `[0, 1]`, `rationale` không rỗng, và `citations` phải khớp nguyên văn với ticket gốc (hallucination guard). Trượt -> dừng ngay (`stopped_gate_1`), đẩy vào DLQ, tuyệt đối không gọi `generate_tests`.
  - `Gate 2 (gate_2_tests)`: Kiểm tra đủ >= 2 ca test, `id` duy nhất, có `steps`/`expected`, mọi `citation` khớp nguyên văn ticket gốc, và riêng tuyến `security` bắt buộc có ít nhất 1 ca `security` hoặc `negative`.
- **Router có ngưỡng tin cậy & nhánh dự phòng:**
  - `CONFIDENCE_THRESHOLD = 0.75`.
  - Nếu `category in {"ambiguous", "unknown"}` hoặc `confidence < 0.75` -> tuyến `escalate_human` (`escalated_low_confidence`).
  - Nếu `category == "docs"` -> tuyến `escalate_docs_queue` (không gọi bộ sinh test code).
  - Nếu `bug` / `feature` / `security` đủ ngưỡng -> tuyến sinh test chuyên biệt tương ứng.
- **Evaluation gateway & vận hành:**
  - Chặn vòng lặp vô hạn: đồ thị không chu trình + timeout toàn lượt `RUN_TIMEOUT_S = 120s`.
  - Chính sách retry: tối đa `3` lần, chỉ retry lỗi tạm thời (`429, 500, 502, 503, 504, 529` / lỗi mạng), exponential backoff + jitter; hết lượt hoặc trượt gate -> ghi `dlq.jsonl`.
  - Sẵn sàng prompt caching: tách `SHARED_SYSTEM_PREFIX` tĩnh dùng chung cho Stage 1 & Stage 3 (`cached_prefix_hash`).
  - Truy vết: mỗi lượt chạy có `trace_id`, ghi trạng thái từng bước, token (gồm `cached_tokens` nếu API trả về), độ trễ, số lần thử và lý do dừng.
