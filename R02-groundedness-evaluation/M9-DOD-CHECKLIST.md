# Đối chiếu DoD Module M9 · RAG (`dod?m=m9`)

> Tài liệu này trả lời đầy đủ cả **6 mục bắt buộc** trên `https://aim-training-tan.vercel.app/dod?m=m9` cho cặp bài **R01 + R02**.

## Mục 1 · Concept (`met-g9-01`)
- **R01 — Grounded generation:** Tạo câu trả lời dựa trên bằng chứng truy xuất được đưa vào ngữ cảnh kèm trích dẫn nguồn.
- **R02 — RAG evaluation:** Đánh giá tách biệt chất lượng tầng **truy xuất** (`recall@k`, `precision@k`, `MRR`) và tầng **trả lời** (`faithfulness`, `answer relevance`, `citation accuracy`, `abstention rate`).

## Mục 2 · Definition (`met-g9-02`)
- **RAG (theo cách hiểu riêng):** là **quy trình 3 bước `retrieve → augment → generate`** trên một kho tri thức đáng tin cậy — không phải là nơi "đổ PDF/quy tắc vào rồi để đó". Khi có câu hỏi, hệ thống tìm vài đoạn liên quan nhất (giữ nguyên nguồn gốc), ghép vào prompt cùng các quy tắc bắt buộc (nằm cố định trong system prompt/code), rồi để model sinh câu trả lời có trích dẫn hoặc từ chối khi thiếu căn cứ.
- **Cách đánh giá RAG:** phải chấm riêng hai tầng để biết lỗi nằm ở đâu — nếu truy xuất sai chunk (`recall@k` thấp) thì sửa chunking/embedding/reranker; nếu truy xuất đúng chunk nhưng model vẫn bịa hoặc đảo nghĩa (`faithfulness` thấp) thì sửa prompt/grounding/verifier.

## Mục 3 · Situation to apply (`met-g9-03`)
- **Khi nào cần RAG cho skill hoặc agent?** Khi tri thức lớn hơn ngân sách ngữ cảnh hợp lý, thường xuyên thay đổi, hoặc cần kiểm chứng nguồn gốc từng khẳng định (runbook, tài liệu onboarding, chính sách nội bộ). Quy tắc bắt buộc (bảo mật, format output, coding standard) vẫn phải đặt trong system prompt / `SKILL.md` / code vì retrieval có thể bỏ sót.
- **Khi nào chọn Classic RAG vs Agentic RAG?**
  - **Classic RAG (pipeline):** câu hỏi dự đoán được, chỉ cần truy xuất 1 lần rồi trả lời (vd: trợ lý onboarding BookRoom R01, Q&A tài liệu). Độ trễ thấp, chi phí dễ dự đoán.
  - **Agentic RAG (retrieval như tool):** câu hỏi điều tra nhiều bước, cần tự viết lại query, kết hợp nhiều nguồn hoặc kiểm tra chéo (vd: điều tra sự cố production qua logs + runbooks + git history).

## Mục 4 · Case study (`met-g9-04`)
- **R01 — Onboarding knowledge assistant (BookRoom):** 5 tài liệu Markdown (15 chunks, 4.675 ký tự). Truy xuất chỉ lấy `top_k=3` chunks (**giảm 77.4%–81.8%** ngữ cảnh), giữ đủ file + dòng `#Lstart-Lend`. Trích dẫn `[chunk_id]` giúp người mới và reviewer bấm ngược về đúng đoạn tài liệu gốc để kiểm chứng.
- **R02 — Abstain when policy is absent:** Khi người mới hỏi chính sách không tồn tại (nghỉ phép, thưởng Tết, WFH, mật khẩu VPN, trợ cấp gửi xe, Kubernetes), tầng retrieval chặn bằng ngưỡng `dense >= 0.60` (`0 chunks`) và hệ thống trả đúng `"Không tìm thấy trong tài liệu dự án."` thay vì đoán mò.

## Mục 5 · Grounded RAG prompt — `PE 15` (`met-g9-05`)
Triển khai thực tế tại hàm `build_pe15_grounded_messages()` trong [run_eval.py](./run_eval.py):
- **Metadata từng chunk:** `id`, `title`, `date` (`updated_at`), `source` (`file#Lstart-Lend`).
- **Trích dẫn:** mẫu **quote-then-answer** (trích nguyên văn ngắn kèm `[chunk_id]` và ngày cập nhật trước khi kết luận).
- **Câu từ chối chính xác:** `"Không tìm thấy trong tài liệu dự án."`.
- **Tách ranh giới dữ liệu/chỉ dẫn:** toàn bộ nội dung tài liệu truy xuất đặt ở **user turn** (đánh dấu chỉ đọc, không đáng tin), quy tắc bắt buộc đặt ở **`system_instruction`**.
- **Giải quyết mâu thuẫn (`prefer the most recent`):** đã chạy LIVE ca `booking-rules-old#01` (`2026-06-01`, hủy trước 30 phút) vs `booking-rules#02` (`2026-12-15`, hủy trước 60 phút) — kết quả xem mục 5 của [report-live.md](./report-live.md).

## Mục 6 · Long context vs Retrieval & Stop rule cho Agentic RAG — `PE 14`, `AG 17` (`met-g9-06`)

### Bảng quyết định: Long Context vs Retrieval (`PE 14`)
| Tiêu chí | Long Context (gửi thẳng toàn bộ) | Retrieval / RAG (`top_k=3`) |
|---|---|---|
| **Kích thước corpus** | Phù hợp khi corpus nhỏ & ít đổi (vd: 5 file onboarding BookRoom = `4.675` ký tự ≈ 1.5k tokens, hoặc `SKILL.md` nhỏ) | Bắt buộc khi corpus lớn (hàng chục–hàng nghìn tài liệu, vượt ngân sách token/chi phí) |
| **Độ trễ & chi phí** | Tăng tuyến tính theo kích thước corpus ở **mọi lượt gọi** (trừ khi tận dụng tốt prompt caching) | Giảm mạnh context mỗi câu (**-77% đến -100%** ở R01), thêm 1 bước search/embed rất nhanh |
| **Bề mặt prompt injection** | **Lớn hơn** — mọi tài liệu độc hại/lỗi thời đều nằm trong prompt ở mọi câu hỏi | **Nhỏ hơn** — chỉ chunk liên quan (và sau này qua ACL) mới vào user turn; tách biệt rõ khỏi system prompt |
| **Độ chính xác / kiểm chứng** | Dễ bị *lost-in-the-middle* khi tài liệu dài hoặc có nhiều bản cũ–mới | Ép model chỉ đọc vài chunk sát nhất, gắn `chunk_id` & `#Lstart-Lend` rõ ràng |

> **Lựa chọn thực tế cho BookRoom:** Với riêng 5 file demo (4.675 ký tự), long context + prompt caching là *đủ nhanh và đơn giản*; ta vẫn chọn **RAG pipeline** vì bài toán thật (toàn bộ docs kỹ thuật + runbook + ADR + chính sách HR) sẽ nhanh chóng vượt quy mô long context, cần kiểm soát **injection surface**, và cần **provenance/ACL** từng đoạn.

### Quy tắc dừng (Stop rule) cho Agentic RAG (`AG 17`)
Khi nâng từ Classic RAG lên Agentic RAG (agent tự gọi tool `search_docs(query, top_k=3)` nhiều vòng), bắt buộc cưỡng chế **2 điều kiện dừng** trong code:
1. **Đủ bằng chứng chéo:** đã thu thập được **≥ 2 nguồn (source/doc_id) độc lập xác nhận cho mỗi câu hỏi con (sub-question)**; hoặc
2. **Hết ngân sách tìm kiếm:** chạm giới hạn cứng (vd: tối đa `4` lần gọi tool tìm kiếm hoặc `max_search_tokens` / `timeout`) → dừng ngay, tổng hợp từ những gì đã có và **abstain rõ ràng** cho các phần còn thiếu bằng chứng (tuyệt đối không đoán bù).
