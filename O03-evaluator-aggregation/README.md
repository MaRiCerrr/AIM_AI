# O03 — Evaluator & aggregation

Bài thực hành module **M6 · Orchestrator**: tổng hợp đề xuất release từ nhiều worker (`w-tests`, `w-security`, `w-perf`), chấm bằng rubric có trọng số và vòng tự sửa có giới hạn.

- **Trạng thái:** Đã chạy test offline (`4/4`) và vòng chấm–sửa thật (`gemini-3.5-flash-lite`), chờ push & điền form.
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Log trước/sau khi sửa & hiệu chuẩn:** [log-evaluator-aggregation.md](log-evaluator-aggregation.md) | dữ liệu thô: [run-result.json](run-result.json)

## Cấu trúc thư mục
- `worker_outputs.json`: Output có cấu trúc và mã event thật của 3 worker (`TEST-01..03`, `SEC-01..03`, `PERF-01..03`).
- `evaluator_o03.py`: Rubric 4 tiêu chí có trọng số (`grounding 0.40`, `coverage 0.25`, `risk_consistency 0.20`, `actionability 0.15`), `ACCEPT_THRESHOLD=8.0`, prompt giám khảo LLM độc lập (`EVALUATOR_SYSTEM`) và hàm `calibrate_evaluator()`.
- `aggregator.py`: Vòng `evaluator-optimizer` với `MAX_ROUNDS=3`, dừng sớm khi `accepted` hoặc `no_improvement`, luôn chọn **`best_draft`** (không mặc định chọn bản cuối).
- `calibration_set.json`: 30 mẫu đánh giá để hiệu chuẩn evaluator (`AG 12`).
- `gemini.py`, `chay_thu.py`, `test_o03.py`.

## Kết quả chạy thật (`gemini-3.5-flash-lite`)

### 1. Kiểm thử hồi quy evaluator trên 30 mẫu tham chiếu nội bộ *(CHƯA phải nhãn người chấm thật)*
- **Số mẫu:** `30` | **MAE:** `1.463` (thang 0..10) | **Pearson r:** `0.972` | **Pass/Fail agreement:** `100.0%` (`30/30`).
- **Hạn chế trung thực (`AG 12`):** Nhãn trong `calibration_set.json` là **nhãn tham chiếu tự tạo nội bộ để kiểm thử hồi quy logic rubric**, **CHƯA phải** 30–50 đánh giá mù do con người thật chấm trên dữ liệu thực tế. Do đó **không tự đánh dấu `Đạt` giả cho mục `AG 12`** cho đến khi có dữ liệu người chấm thật.

### 2. Trước và sau khi sửa (`stop_reason=accepted`, `2/3` vòng, `2,773` token)

| Vòng | Decision | Grounding | Coverage | Risk | Actionability | Tổng điểm | Đạt |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 (trước) | `GO` | 5.00 | 3.33 | 1.00 | 7.50 | **4.16** | FAIL |
| 2 (sau — **được chọn**) | `CONDITIONAL_GO` | 10.00 | 10.00 | 10.00 | 10.00 | **10.00** | PASS |

- Vòng 1 bị bắt đủ 4 lỗi: bịa `PERF-99`, thiếu góc nhìn `w-security` / `w-perf`, chọn `GO` dù `w-security` báo `high`, và chỉ có 1 action chung chung.
- Vòng 2 sửa sạch cả 4 lỗi dựa trên feedback cụ thể, đổi sang `CONDITIONAL_GO` kèm điều kiện vá `auth-jwt >= 3.2.4` (`CVE-2026-4412`) và bật rate limit `/api/export`.
- **Independent LLM judge:** `{'factual_consistent': True, 'issues': []}` (prompt tách biệt hoàn toàn với generator).

## Cách chạy
```bash
python -B -m unittest -v test_o03.py
python -B chay_thu.py

# Quy trình đánh giá mù thật cho AG 12 (bạn tự điền 2 cột human_score_0_10 & human_pass_0_or_1):
python -B run_blind_calibration.py --export
python -B run_blind_calibration.py
```

## Đối chiếu checklist AIM (`O03` & `AG 12`)
- **`/roadmap` `c0`** (`Bản tổng hợp chỉ dùng ý có trong output của worker`): `evaluate_draft()` kiểm tra xác định mọi `source_worker` và `evidence_ref`, vòng 2 đạt `grounding=10.0` và LLM judge xác nhận `factual_consistent=True`.
- **`/roadmap` `c1`** (`Vòng chấm và sửa có số lần tối đa`): `MAX_ROUNDS=3`, dừng ở vòng 2 (`accepted`); kiểm chứng `no_improvement` và ship `best_draft` trong `test_ships_best_draft_not_last_and_stops_on_no_improvement`.
- **DoD M6 mục 3 (`O03`)**: Rubric có trọng số + vòng sửa có giới hạn kèm log trước/sau ở [log-evaluator-aggregation.md](log-evaluator-aggregation.md).
- **DoD M6 mục 6 (`AG 12`) — đạt một phần (chờ dữ liệu người thật):**
  - ✅ Dùng **prompt evaluator độc lập** (`EVALUATOR_SYSTEM`) tách khỏi prompt generator (cùng model `gemini-3.5-flash-lite`).
  - ✅ Code chọn **`best_draft`** thay vì bản cuối (đã kiểm chứng bằng unit test offline `test_ships_best_draft_not_last_and_stops_on_no_improvement`; bản chạy thật dừng ở vòng 2 vì đạt `10.0`).
  - ⏳ **Chưa có 30–50 đánh giá mù từ con người thật** (`calibration_set.json` mới là tập kiểm thử hồi quy nội bộ).
