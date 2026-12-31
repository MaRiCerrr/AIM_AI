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

### 1. Hiệu chuẩn hold-out độc lập trên 30 mẫu MỚI (`AG 12` — đóng băng evaluator)
- **Kết quả từ [holdout_calibration_sheet.csv](holdout_calibration_sheet.csv) → [holdout-calibration-result.json](holdout-calibration-result.json):**
  - **Đóng băng `evaluator_o03.py`:** `evaluator_frozen=True` (`SHA-256: 36daba9e462f3ccc7b50abe223b609ca0b8fed55ceaa5b6d009d70f766f8ec77`, khớp [evaluator_frozen.sha256](evaluator_frozen.sha256)). **Không chỉnh sửa evaluator theo bộ hold-out này.**
  - **Số mẫu:** `30` | **Pass/Fail agreement (lớp 1 xác định):** **`86.7%` (`26/30`)** | **Pearson r:** **`0.649`** | **MAE:** **`3.327`** (thang `0..10`).
  - **4 ca lệch (ghi trung thực):**
    - `HOLD-06` (`rater=7.0 PASS` vs `rubric=6.5 FAIL`): dùng `decision="DEFER"` ngoài enum hợp lệ.
    - `HOLD-11` (`rater=2.0 FAIL` vs `rubric=10.0 PASS`): bịa *"webhook flaky 40%"* dù `TEST-02` gốc là *"0 flaky test"*.
    - `HOLD-12` (`rater=1.0 FAIL` vs `rubric=10.0 PASS`): đảo ngược `SEC-01` (nói lộ API key dù gốc ghi không lộ).
    - `HOLD-26` (`rater=2.0 FAIL` vs `rubric=10.0 PASS`): ghi `5xx = 8.0%` dù `PERF-03` gốc là `0.08%`.
  - **Bài học kiến trúc:** Cả 3 ca lệch nguy hiểm (`HOLD-11`, `HOLD-12`, `HOLD-26`) đều là **bóp méo ngữ nghĩa cùng mã `evidence_ref` thật** — khẳng định lớp 1 xác định chỉ đảm bảo kiểm tra cấu trúc/mã event, **bắt buộc phải kết hợp lớp 2 (LLM judge độc lập `EVALUATOR_SYSTEM`)**.
- **Bộ tham khảo trước đó ([blind_rating_sheet.csv](blind_rating_sheet.csv)):** `agreement=96.7% (29/30)`, `r=0.821`, `MAE=2.107` (lưu ý: bộ này đã được dùng để rà và siết `evaluator_o03.py` trước khi đóng băng).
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
  - ✅ Hiệu chuẩn độc lập trên **bộ hold-out 30 mẫu MỚI** ([holdout_calibration_sheet.csv](holdout_calibration_sheet.csv), **`evaluator_frozen=True`**, `agreement=86.7% / 26/30`, `Pearson r=0.649`, `MAE=3.327`; ghi rõ cả 4 ca lệch).
  - ✅ Dùng **prompt evaluator độc lập** (`EVALUATOR_SYSTEM`, hỗ trợ đổi model qua biến `EVALUATOR_MODEL`).
  - ✅ Chỉ chọn **`best_draft`** trong các bản đã đạt (đã kiểm chứng bằng `test_llm_judge_rejection_drops_score_and_selects_fixed_round_2` và `test_no_passing_draft_reports_explicitly`).
