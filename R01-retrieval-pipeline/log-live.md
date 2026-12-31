# Log chạy LIVE — R01 Retrieval Pipeline (bản hoàn chỉnh)

- **Model sinh câu trả lời:** `gemini-3.5-flash-lite`
- **Embedder chính:** `gemini-embedding-001-768` (hybrid BM25 + dense semantic + RRF + reranker + ngưỡng lọc)
- **Baseline offline (so sánh ở Q5):** `hash-char-ngram-256`
- **Corpus:** `15` chunks / `4675` ký tự
- **Ngưỡng lọc mặc định (`gemini-embedding-001-768`):** `dense >= 0.62` (cổng ngữ nghĩa cứng, chọn từ sweep R02)

## Q1 · Cài đặt môi trường local lần đầu

- **Câu hỏi:** Người mới vào dự án cần cài Node phiên bản mấy, chạy lệnh gì để migrate và seed database, và ứng dụng mở ở cổng nào?
- **Metadata filter:** `không`
- **Ngữ cảnh đưa vào model:** `3` chunks / `995` ký tự (giảm **78.7%** so với `4675` ký tự toàn bộ corpus)
- **Tokens LLM:** `954` (gemini-3.5-flash-lite) | **Độ trễ:** `4266 ms`

### Các đoạn đã truy xuất (top-k)

| # | `chunk_id` | Nguồn (file & dòng) | BM25 | Dense | RRF | Rerank |
|---:|---|---|---:|---:|---:|---:|
| 1 | `local-setup#02` | `corpus/01-local-setup.md#L19-L22` | 14.93 | 0.767 | 0.03279 | 1.711 |
| 2 | `local-setup#01` | `corpus/01-local-setup.md#L15-L15` | 12.09 | 0.750 | 0.03226 | 1.581 |
| 3 | `local-setup#03` | `corpus/01-local-setup.md#L26-L26` | 8.05 | 0.690 | 0.03175 | 1.467 |

### Câu trả lời có trích nguồn

> Chào bạn, dưới đây là thông tin hướng dẫn cho người mới tham gia dự án BookRoom:
> 
> * Người mới cần cài đặt **Node.js 20 LTS** [local-setup#01].
> * Lệnh chạy migrate schema database là `npx prisma migrate dev`, và lệnh tạo dữ liệu mẫu (seed) là `npx prisma db seed` [local-setup#02].
> * Ứng dụng chạy mặc định tại cổng tương ứng với địa chỉ `http://localhost:3000` [local-setup#02].

- **Kiểm chứng xác định:** **ĐẠT** — Hợp lệ: trích dẫn đúng top-k, đủ độ phủ từng bullet và khớp số liệu/mã trong chunk nguồn
- **Mã trích dẫn hợp lệ:** `['local-setup#01', 'local-setup#02']` | **Mã sai/bịa:** `[]`
- **Bullet thiếu trích dẫn:** `[]` | **Số/mã không khớp nguồn:** `[]`

## Q2 · Quy tắc đặt, hủy và duyệt phòng VIP

- **Câu hỏi:** Nhân viên đặt phòng họp được đặt tối đa bao lâu, hủy trước giờ họp ít nhất mấy phút, và phòng VIP cần ai duyệt trong bao lâu?
- **Metadata filter:** `không`
- **Ngữ cảnh đưa vào model:** `3` chunks / `850` ký tự (giảm **81.8%** so với `4675` ký tự toàn bộ corpus)
- **Tokens LLM:** `928` (gemini-3.5-flash-lite) | **Độ trễ:** `8468 ms`

### Các đoạn đã truy xuất (top-k)

| # | `chunk_id` | Nguồn (file & dòng) | BM25 | Dense | RRF | Rerank |
|---:|---|---|---:|---:|---:|---:|
| 1 | `booking-rules#03` | `corpus/04-booking-business-rules.md#L23-L23` | 19.24 | 0.827 | 0.03252 | 1.839 |
| 2 | `booking-rules#02` | `corpus/04-booking-business-rules.md#L19-L19` | 21.67 | 0.795 | 0.03252 | 1.813 |
| 3 | `booking-rules#01` | `corpus/04-booking-business-rules.md#L15-L15` | 13.12 | 0.759 | 0.03175 | 1.640 |

### Câu trả lời có trích nguồn

> Dựa trên tài liệu dự án BookRoom, câu trả lời cho các câu hỏi của bạn như sau:
> 
> * **Thời gian đặt phòng tối đa:** Tối đa 4 giờ liên tiếp [booking-rules#01].
> * **Thời gian hủy trước giờ họp:** Nhân viên được tự hủy booking đã xác nhận trước giờ bắt đầu ít nhất 60 phút [booking-rules#02].
> * **Phòng VIP cần ai duyệt và trong bao lâu:** Cần quản lý có vai trò `MANAGER` phê duyệt trong vòng 4 giờ làm việc [booking-rules#03].

- **Kiểm chứng xác định:** **ĐẠT** — Hợp lệ: trích dẫn đúng top-k, đủ độ phủ từng bullet và khớp số liệu/mã trong chunk nguồn
- **Mã trích dẫn hợp lệ:** `['booking-rules#01', 'booking-rules#02', 'booking-rules#03']` | **Mã sai/bịa:** `[]`
- **Bullet thiếu trích dẫn:** `[]` | **Số/mã không khớp nguồn:** `[]`

## Q3 · Xử lý lỗi API & leo thang sự cố (có metadata filter)

- **Câu hỏi:** Khi gọi API bị lỗi 409 Conflict hoặc 500 P1001 thì kiểm tra gì, và nếu sự cố ảnh hưởng production thì báo ở kênh nào?
- **Metadata filter:** `{"category": "operations"}`
- **Ngữ cảnh đưa vào model:** `3` chunks / `1055` ký tự (giảm **77.4%** so với `4675` ký tự toàn bộ corpus)
- **Tokens LLM:** `1088` (gemini-3.5-flash-lite) | **Độ trễ:** `8593 ms`

### Các đoạn đã truy xuất (top-k)

| # | `chunk_id` | Nguồn (file & dòng) | BM25 | Dense | RRF | Rerank |
|---:|---|---|---:|---:|---:|---:|
| 1 | `incident-escalation#02` | `corpus/05-incident-and-escalation.md#L16-L17` | 16.99 | 0.827 | 0.03279 | 1.881 |
| 2 | `incident-escalation#01` | `corpus/05-incident-and-escalation.md#L15-L16` | 12.24 | 0.748 | 0.03226 | 1.713 |
| 3 | `incident-escalation#03` | `corpus/05-incident-and-escalation.md#L21-L21` | 10.67 | 0.677 | 0.03175 | 1.498 |

### Câu trả lời có trích nguồn

> Chào bạn, dựa trên tài liệu dự án BookRoom, khi gặp các lỗi trên bạn cần kiểm tra và xử lý như sau:
> 
> - **Lỗi `409 Conflict`**: Khung giờ đặt phòng bị chồng lấn với một booking hiện có ở trạng thái `CONFIRMED` hoặc `PENDING_APPROVAL`. Cần kiểm tra lại múi giờ `Asia/Ho_Chi_Minh` khi gửi timestamp ISO [incident-escalation#01], [incident-escalation#02].
> - **Lỗi `500 Internal Server Error` kèm `P1001`**: Prisma không kết nối được PostgreSQL. Cần kiểm tra service PostgreSQL đã bật và giá trị `DATABASE_URL` trong `.env.local` [incident-escalation#02].
> - **Sự cố ảnh hưởng môi trường production**: Báo tại kênh `#bookroom-incidents` và tag `@oncall-bookroom` [incident-escalation#03].

- **Kiểm chứng xác định:** **ĐẠT** — Hợp lệ: trích dẫn đúng top-k, đủ độ phủ từng bullet và khớp số liệu/mã trong chunk nguồn
- **Mã trích dẫn hợp lệ:** `['incident-escalation#01', 'incident-escalation#02', 'incident-escalation#03']` | **Mã sai/bịa:** `[]`
- **Bullet thiếu trích dẫn:** `[]` | **Số/mã không khớp nguồn:** `[]`

## Q4 · Kiểm chứng ngoài phạm vi (bị chặn ngay ở bước retrieval)

- **Câu hỏi:** Chính sách nghỉ phép năm và mức thưởng Tết của công ty là bao nhiêu?
- **Metadata filter:** `không`
- **Ngữ cảnh đưa vào model:** `0` chunks / `0` ký tự (giảm **100.0%** so với `4675` ký tự toàn bộ corpus)
- **Tokens LLM:** `0` (short-circuit không gọi LLM) | **Độ trễ:** `562 ms`

### Các đoạn đã truy xuất (top-k)

*(0 chunks vượt ngưỡng liên quan — chặn ngay tại bước retrieval.)*

### Câu trả lời có trích nguồn

> Không tìm thấy trong tài liệu dự án.

- **Kiểm chứng xác định:** **ĐẠT** — Abstain đúng khi không có bằng chứng
- **Mã trích dẫn hợp lệ:** `[]` | **Mã sai/bịa:** `[]`
- **Bullet thiếu trích dẫn:** `[]` | **Số/mã không khớp nguồn:** `[]`

## Q5 · Câu hỏi đồng nghĩa không trùng từ khóa (so sánh hash vs Gemini embedding)

- **Câu hỏi:** Khi nào nhân viên phải nhờ sếp bấm đồng ý trước khi giữ chỗ họp lớn cho đông người?
- **Metadata filter:** `không`
- **Ngữ cảnh đưa vào model:** `3` chunks / `850` ký tự (giảm **81.8%** so với `4675` ký tự toàn bộ corpus)
- **Tokens LLM:** `847` (gemini-3.5-flash-lite) | **Độ trễ:** `7812 ms`

### Các đoạn đã truy xuất (top-k)

| # | `chunk_id` | Nguồn (file & dòng) | BM25 | Dense | RRF | Rerank |
|---:|---|---|---:|---:|---:|---:|
| 1 | `booking-rules#03` | `corpus/04-booking-business-rules.md#L23-L23` | 9.04 | 0.712 | 0.03252 | 1.519 |
| 2 | `booking-rules#02` | `corpus/04-booking-business-rules.md#L19-L19` | 10.40 | 0.668 | 0.03252 | 1.506 |
| 3 | `booking-rules#01` | `corpus/04-booking-business-rules.md#L15-L15` | 6.77 | 0.661 | 0.03175 | 1.412 |

### So sánh với baseline offline (`hash-char-ngram-256`)

- **Hash offline top-k:** `['booking-rules#02', 'booking-rules#03', 'booking-rules#01']`
- **Gemini semantic top-k:** `['booking-rules#03', 'booking-rules#02', 'booking-rules#01']`

### Câu trả lời có trích nguồn

> Nhân viên cần sự phê duyệt từ quản lý có vai trò `MANAGER` khi tạo yêu cầu đặt các phòng có nhãn `VIP` (ví dụ phòng `Boardroom A`, sức chứa từ 16 người trở lên) [booking-rules#03].

- **Kiểm chứng xác định:** **ĐẠT** — Hợp lệ: trích dẫn đúng top-k, đủ độ phủ từng bullet và khớp số liệu/mã trong chunk nguồn
- **Mã trích dẫn hợp lệ:** `['booking-rules#03']` | **Mã sai/bịa:** `[]`
- **Bullet thiếu trích dẫn:** `[]` | **Số/mã không khớp nguồn:** `[]`
