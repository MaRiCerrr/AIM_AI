# Đề bài O01 — Routing & worker orchestration

## Bối cảnh
Hệ thống bán lẻ gặp sự cố ở 4 hệ thống con: `auth`, `payments`, `database`, `gateway`. Dữ liệu log và metrics của từng hệ thống con nằm tách biệt trong thư mục `subsystems/`.

Cần xây dựng bộ phân loại sự cố (incident triage) so sánh hai pattern điều phối:
1. **Simple Routing (thử trước):** Một bước phân loại duy nhất chọn đúng 1 hệ thống con đã biết, rồi chạy đúng 1 worker cho hệ thống đó.
2. **Orchestrator-Workers (có giới hạn cứng):** Điều phối viên lập kế hoạch phân việc động (`DelegationPlan`), giao các worker có ngữ cảnh cô lập chạy song song có trần, và tổng hợp nguyên nhân gốc dựa trên bằng chứng từ các worker thành công.

## Bộ đánh giá (4 sự cố)
- `INC-01` (`single_subsystem`): Đăng nhập SSO trả lỗi 401 liên tục (`expected: auth`).
- `INC-02` (`single_subsystem`): Cảnh báo trùng giao dịch khi retry webhook/checkout (`expected: payments`).
- `INC-03` (`multi_subsystem`): Checkout quay vòng báo 504, đơn kẹt pending, đăng nhập chậm (`expected: gateway, payments, database`).
- `INC-04` (`ambiguous_cross_subsystem`): Hệ thống chập chờn toàn bộ sau deploy sáng nay (`expected: auth, payments, database`).

## Ràng buộc & tiêu chí đạt
1. **Thử routing đơn giản trước khi dùng orchestrator** (`c0` trên `/roadmap`).
2. **Số worker có giới hạn cứng** (`c1` trên `/roadmap`):
   - `MAX_WORKERS = 3` (nếu planner đề xuất > 3 thì validator cắt và ghi `guard_notes`).
   - `MAX_CONCURRENCY = 2`, `WORKER_TIMEOUT_S = 60s`, `WORKER_MAX_STEPS = 3`.
   - Cấm đệ quy: `orchestrator` không nằm trong `ALLOWED_SUBSYSTEMS`.
3. **Chọn routing vs orchestrator-workers có lý giải bằng văn bản** (DoD M6 mục 1 `O01`).
4. **Truy vết bằng chứng & graceful degradation:**
   - Tổng hợp chỉ được dùng `claim` gắn với `source_worker` thành công và `evidence_ref` có thật trong output của worker đó.
   - Nếu có worker lỗi hoặc timeout, các worker khác vẫn hoàn tất và `failed_subtasks` được liệt kê tường minh trong bản tổng hợp.
5. **Chấm xác định bằng code:** `evaluator.py` đo `subsystem_recall`, `evidence_recall`, `keyword_hit_rate`, `hard_cap_ok`, `no_self_spawn`, `grounding_ok`, token và độ trễ.
