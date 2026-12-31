# Đề bài O03 — Evaluator & aggregation

## Bối cảnh
Tổng hợp đề xuất phát hành (consolidated release recommendation) từ 3 worker độc lập: `w-tests`, `w-security`, `w-perf` ([worker_outputs.json](worker_outputs.json)). Có xung đột thực tế: tests xanh và performance ổn định, nhưng `w-security` báo lỗ hổng mức `HIGH` (`CVE-2026-4412`, `SEC-02`).

## Yêu cầu bắt buộc
1. **Bản tổng hợp chỉ dùng ý có trong output của worker** (`/roadmap` `c0`):
   - Mọi `claim` phải gắn `source_worker` và `evidence_ref` tồn tại trong output của worker đó.
   - Không bịa số liệu hay mã event ngoài output đầu vào.
2. **Vòng chấm và sửa có số lần tối đa** (`/roadmap` `c1`):
   - `MAX_ROUNDS = 3`, dừng sớm khi đạt ngưỡng (`accepted`) hoặc không cải thiện (`no_improvement`).
3. **Evaluator theo rubric có trọng số & giám khảo độc lập** (DoD M6 mục 3 `O03`, `AG 12`):
   - `grounding` (`0.40`), `coverage` (`0.25`), `risk_consistency` (`0.20`), `actionability` (`0.15`), ngưỡng `ACCEPT_THRESHOLD = 8.0`.
   - Kiểm tra xác định bằng code trước, sau đó gọi LLM judge với **prompt tách biệt hoàn toàn** với generator.
   - Có script hiệu chuẩn trên **30 mẫu tham chiếu nội bộ** (`calibration_set.json`, **chưa phải** đánh giá mù của con người thật cho `AG 12`) và **luôn trả về bản nháp tốt nhất (`best_draft`)**, không mặc định lấy bản cuối cùng.
4. **Bằng chứng trước và sau khi sửa:** Bắt đầu từ bản nháp `v1` cố tình sai (bịa `PERF-99`, thiếu `w-security`, chọn `GO` dù `severity=high`) và lưu log cả 2 vòng.
