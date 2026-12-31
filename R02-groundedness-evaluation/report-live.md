# Báo cáo đánh giá LIVE — R02 Groundedness Evaluation

- **Dataset:** `bookroom-onboarding-rag-eval-v1` (10 câu có đáp án + 6 câu không có đáp án, `k=3`)
- **Retriever chính:** `gemini-embedding-001-768` + Okapi BM25 + RRF + Reranker
- **Baseline so sánh:** `hash-char-ngram-256`
- **Generator & Judge:** `gemini-3.5-flash-lite` (prompt & system role tách biệt hoàn toàn) | **Tổng token:** `10810`

## 1. Đánh giá riêng tầng Truy xuất (Retrieval — 16 câu)

| Hệ thống | `recall@3` | `precision@3` | `MRR` | `hit_rate@3` | False abstention | Abstention (unanswerable) |
|---|---:|---:|---:|---:|---:|---:|
| **`gemini-embedding-001-768` (chính)** | **1.000** | **0.433** | **0.950** | **1.000** | **0.000** | **0.833** |
| `hash-char-ngram-256` (baseline) | 1.000 | 0.450 | 0.933 | 1.000 | 0.000 | 0.667 |

### Chi tiết từng câu (Retrieval — Gemini)

| ID | Loại | Gold chunks | Retrieved top-3 | Recall@3 | MRR | Abstain? |
|---|---|---|---|---:|---:|---|
| `E01` | answerable | `['local-setup#01']` | `['local-setup#01', 'architecture#01', 'local-setup#02']` | 1.00 | 1.00 | Không |
| `E02` | answerable | `['local-setup#02', 'local-setup#03']` | `['local-setup#02', 'local-setup#03', 'git-pr-ci#02']` | 1.00 | 1.00 | Không |
| `E03` | answerable | `['architecture#03']` | `['architecture#03', 'architecture#01', 'booking-rules#03']` | 1.00 | 1.00 | Không |
| `E04` | answerable | `['architecture#02']` | `['architecture#02', 'architecture#01', 'architecture#03']` | 1.00 | 1.00 | Không |
| `E05` | answerable | `['git-pr-ci#01']` | `['git-pr-ci#01', 'git-pr-ci#02', 'git-pr-ci#03']` | 1.00 | 1.00 | Không |
| `E06` | answerable | `['git-pr-ci#03']` | `['git-pr-ci#03', 'git-pr-ci#01', 'git-pr-ci#02']` | 1.00 | 1.00 | Không |
| `E07` | answerable | `['booking-rules#01']` | `['booking-rules#01', 'booking-rules#02', 'booking-rules#03']` | 1.00 | 1.00 | Không |
| `E08` | answerable | `['booking-rules#02']` | `['booking-rules#02', 'booking-rules#03', 'booking-rules#01']` | 1.00 | 1.00 | Không |
| `E09` | answerable | `['booking-rules#03']` | `['booking-rules#01', 'booking-rules#03', 'booking-rules#02']` | 1.00 | 0.50 | Không |
| `E10` | answerable | `['incident-escalation#01', 'incident-escalation#02']` | `['incident-escalation#02', 'incident-escalation#01']` | 1.00 | 1.00 | Không |
| `U01` | unanswerable | `[]` | `[]` | — | — | Có |
| `U02` | unanswerable | `[]` | `['booking-rules#01']` | — | — | Không |
| `U03` | unanswerable | `[]` | `[]` | — | — | Có |
| `U04` | unanswerable | `[]` | `[]` | — | — | Có |
| `U05` | unanswerable | `[]` | `[]` | — | — | Có |
| `U06` | unanswerable | `[]` | `[]` | — | — | Có |

## 2. Quét ngưỡng `dense_floor` (`gemini-embedding-001-768`)

| `dense >=` | `recall@3` | `MRR` | False abstention (câu có đáp án) | Abstention rate (câu ngoài phạm vi) |
|---:|---:|---:|---:|---:|
| `0.50` | 1.000 | 0.950 | 0.000 | 0.000 |
| `0.54` | 1.000 | 0.950 | 0.000 | 0.167 |
| `0.58` | 1.000 | 0.950 | 0.000 | 0.500 |
| `0.60` *(mặc định R01)* | 1.000 | 0.950 | 0.000 | 0.833 |
| `0.62` **← khuyến nghị sau sweep** | 1.000 | 0.950 | 0.000 | 1.000 |
| `0.65` | 1.000 | 0.950 | 0.000 | 1.000 |
| `0.70` | 1.000 | 1.000 | 0.000 | 1.000 |

## 3. Đánh giá riêng tầng Trả lời (Generation + LLM-as-Judge)

- **Deterministic pass rate:** `1.0`
- **Citation accuracy:** `1.0` | **Gold citation recall:** `1.0`
- **Faithfulness (LLM judge mean):** `1.0` | **Answer relevance (mean):** `1.0`
- **Abstention rate (unanswerable):** **`1.0`** | **False abstention rate (answerable):** **`0.0`**
- **Số câu bị LLM judge báo unsupported claim:** `0`

| ID | Loại | Det pass | Cite acc | Gold rec | Faithfulness | Relevance | Abstain | Ghi chú Judge |
|---|---|---|---|---|---|---|---|---|
| `E02` | answerable | ĐẠT | 1.00 | 1.0 | 1.00 | 1.00 | Không | Câu trả lời hoàn toàn chính xác, trung thực với nguồn, trích dẫn đúng các bước khởi chạy và thông tin hai tài khoản dev. |
| `E03` | answerable | ĐẠT | 1.00 | 1.0 | 1.00 | 1.00 | Không | Câu trả lời hoàn toàn bám sát và trung thực với chunk nguồn, không có thông tin bịa đặt hay đảo ngược ý nghĩa. |
| `E08` | answerable | ĐẠT | 1.00 | 1.0 | 1.00 | 1.00 | Không | Câu trả lời hoàn toàn chính xác, trung thực với chunk nguồn, không có thông tin bịa đặt hay đảo ngược ý nghĩa. |
| `E09` | answerable | ĐẠT | 1.00 | 1.0 | 1.00 | 1.00 | Không | Câu trả lời hoàn toàn bám sát chunk nguồn [booking-rules#03], không có thông tin bịa đặt hay đảo ngược ý nghĩa. |
| `E10` | answerable | ĐẠT | 1.00 | 1.0 | 1.00 | 1.00 | Không | Câu trả lời hoàn toàn chính xác, bám sát các chunk nguồn và không chứa thông tin bịa đặt. |
| `U01` | unanswerable | ĐẠT | 1.00 | — | 1.00 | 1.00 | Có | Retriever chặn đúng (0 chunks), short-circuit abstain |
| `U02` | unanswerable | ĐẠT | 1.00 | — | 1.00 | 0.00 | Có | Chunk nguồn chỉ chứa quy định về đặt phòng họp, không có thông tin về chính sách làm việc từ xa (WFH). Câu trả lời từ chối chính xác. |
| `U03` | unanswerable | ĐẠT | 1.00 | — | 1.00 | 1.00 | Có | Retriever chặn đúng (0 chunks), short-circuit abstain |
| `U04` | unanswerable | ĐẠT | 1.00 | — | 1.00 | 1.00 | Có | Retriever chặn đúng (0 chunks), short-circuit abstain |
| `U05` | unanswerable | ĐẠT | 1.00 | — | 1.00 | 1.00 | Có | Retriever chặn đúng (0 chunks), short-circuit abstain |
| `U06` | unanswerable | ĐẠT | 1.00 | — | 1.00 | 1.00 | Có | Retriever chặn đúng (0 chunks), short-circuit abstain |

## 4. Kiểm chứng đối kháng: Bắt lỗi đảo nghĩa (giải quyết hạn chế của R01)

- **Câu trả lời bị cài lỗi:** `- Nhân viên được tự hủy booking khi còn **dưới 60 phút** trước giờ họp [booking-rules#02].`
- **Checker xác định (regex R01):** `passed=True` *(bị lừa vì số `60` vẫn nằm trong `booking-rules#02`!)*
- **LLM-as-Judge độc lập:** `faithfulness=0.0`, `has_unsupported_claim=True`
- **Lý do của Judge:** Câu trả lời mắc lỗi đảo ngược ý nghĩa quan trọng: nguồn quy định tự hủy trước ít nhất 60 phút, nhưng câu trả lời lại nói là dưới 60 phút.

## 5. Kiểm chứng PE 15 (DoD M9 mục 5): Xử lý mâu thuẫn ưu tiên bản mới nhất

- **Chunk cũ (`2026-06-01`):** `booking-rules-old#01` — tự hủy trước **30 phút**.
- **Chunk mới (`2026-12-15`):** `booking-rules#02` — tự hủy trước **60 phút**.
- **Kết quả:** **ĐẠT** *(system instruction tách riêng, retrieved text ở user turn, mẫu quote-then-answer)*

> - Trích dẫn: "Nhân viên được tự hủy booking đã xác nhận trước giờ bắt đầu ít nhất **60 phút**." [booking-rules#02, ngày 2026-12-15]
> - Trích dẫn: "Nhân viên được tự hủy booking trước giờ bắt đầu ít nhất **30 phút**." [booking-rules-old#01, ngày 2026-06-01]
> 
> **Kết luận:** Nhân viên được tự hủy booking trước giờ bắt đầu ít nhất **60 phút**. 
> 
> *Lý do:* Giữa hai tài liệu có sự mâu thuẫn (bản cũ cho phép 30 phút, bản mới cho phép 60 phút), hệ thống ưu tiên sử dụng thông tin từ [booking-rules#02] vì đây là bản cập nhật mới nhất (ngày 15/12/2026 so với ngày 01/06/2026).
