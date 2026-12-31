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

### 1. Hiệu chuẩn evaluator trên 30 mẫu (`AG 12`)
- **Kết quả từ [blind_rating_sheet.csv](blind_rating_sheet.csv) → [blind-calibration-result.json](blind-calibration-result.json):**
  - **Số mẫu:** `30` | **MAE:** `2.107` (thang 0..10) | **Pearson r:** `0.821` | **Pass/Fail agreement (lớp 1 xác định):** **`96.7%` (`29/30`)**.
  - **Mẫu lệch duy nhất ở lớp 1:** `BLIND-21` (`human=3.0 FAIL` vs `rubric=10.0 PASS`, `abs_err=7.0`) do bịa `"Worker OOM"` dù `PERF-02` gốc ghi *"chưa chạm OOM"*. Khi chạy **lớp 2 (LLM judge độc lập `EVALUATOR_SYSTEM`)**, model đã bắt đúng (`factual_consistent=False`) và chỉ rõ mâu thuẫn nguyên văn.
- **Lưu ý minh bạch:** Người học đã tự điền `blind_rating_sheet.csv` có tham khảo bảng phân tích trước khi chốt nhãn (giữ đúng tinh thần minh bạch, không phóng đại thành đánh giá mù hoàn toàn).
- **Kiểm thử hồi quy nội bộ (`calibration_set.json`):** `30/30` (`MAE=1.463`, `Pearson r=0.972`) chỉ dùng làm unit test hồi quy tự động.

### 2. Trước và sau khi sửa (`stop_reason=accepted`, `2/3` vòng, `2,790` token)

| Vòng | Decision | Grounding | Coverage | Risk | Actionability | Tổng điểm | Đạt |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 (trước) | `GO` | 5.00 | 3.33 | 1.00 | 7.50 | **4.16** | FAIL |
| 2 (sau — **được chọn**) | `NO_GO` | 10.00 | 10.00 | 10.00 | 10.00 | **10.00** | PASS |

- Vòng 1 bị bắt đủ 4 lỗi: bịa `PERF-99`, thiếu góc nhìn `w-security` / `w-perf`, chọn `GO` dù `w-security` báo `high`, và chỉ có 1 action chung chung.
- Vòng 2 sửa sạch cả 4 lỗi dựa trên feedback cụ thể, đổi sang **`NO_GO`** kèm điều kiện vá `auth-jwt >= 3.2.4` (`CVE-2026-4412`), bật rate limit `/api/export` và theo dõi RAM worker billing trước khi xem xét release lại (khớp nguyên văn [log-evaluator-aggregation.md](log-evaluator-aggregation.md)).
- **Independent LLM judge:** `{'factual_consistent': True, 'issues': []}` (prompt tách biệt hoàn toàn với generator).
- **Sửa theo nhận xét mentor (vòng 2):** Khi giám khảo LLM bác một bản (`factual_consistent=False`), code hạ `grounding=0.0` và khóa `total_score <= 5.0` thay vì giữ `10.0`. `best_draft` chỉ chọn trong các bản **`passed=True`**; nếu không có bản nào đạt thì trả `accepted=False`, `status="no_passing_draft"`, `best_draft=None` (và tách riêng `best_failed_draft` để người xem xét). Đã thêm test `test_llm_judge_rejection_drops_score_and_selects_fixed_round_2` (kịch bản vòng 1 bịa `"RAM tăng 500%"`) và `test_no_passing_draft_reports_explicitly`.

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
- **`/roadmap` `c1`** (`Vòng chấm và sửa có số lần tối đa`): `MAX_ROUNDS=3`, dừng ở vòng 2 (`accepted`); kiểm chứng `no_improvement`, `no_passing_draft` và chọn bản đạt sau khi LLM judge bác vòng 1 trong [test_o03.py](test_o03.py).
- **DoD M6 mục 3 (`O03`)**: Rubric có trọng số + vòng sửa có giới hạn kèm log trước/sau ở [log-evaluator-aggregation.md](log-evaluator-aggregation.md).
- **DoD M6 mục 6 (`AG 12`)**:
  - ✅ Hiệu chuẩn trên **30 mẫu** ở [blind_rating_sheet.csv](blind_rating_sheet.csv) (`agreement=96.7%`, `Pearson r=0.821`, `MAE=2.107`; ca lệch duy nhất `BLIND-21` được lớp 2 LLM judge bắt đúng).
  - ✅ Dùng **prompt evaluator độc lập** (`EVALUATOR_SYSTEM`, hỗ trợ đổi model qua biến `EVALUATOR_MODEL`).
  - ✅ Chỉ chọn **`best_draft`** trong các bản đã đạt (đã kiểm chứng bằng `test_llm_judge_rejection_drops_score_and_selects_fixed_round_2` và `test_no_passing_draft_reports_explicitly`).
