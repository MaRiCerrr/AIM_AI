# W02 — Parallel and evaluator workflows

Bài thực hành module **M7 · Workflow (`Workflow & RAG`)** theo case study gốc: **Parallel test and security review** (hệ thống đặt phòng họp BookRoom).

- **Trạng thái:** Đã chạy thật với `gemini-3.5-flash-lite` và pass **15/15** unit test offline. **Chưa push & chưa điền form.**
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Log chạy:** [log-workflow.md](log-workflow.md) | dữ liệu thô: [run-result.json](run-result.json) | DLQ: [dlq.jsonl](dlq.jsonl)

## Kiến trúc workflow

```text
Input Gate (deterministic)
  └─ fail -> stopped_input_gate (DLQ, không gọi LLM)
  ▼
Sectioning (ThreadPoolExecutor, hard cap max_workers = 2)
  ├─ Branch A: test_review     (chỉ tìm khoảng trống test có bằng chứng trong code) ──┐
  └─ Branch B: security_review (chỉ tìm lỗ hổng bảo mật có bằng chứng trong code)  ──┼─ Hallucination Guard (exact substring citations[])
                                                                                      ▼
                                                                    Fan-in: semantic/citation merge -> rank
                                                                                      ▼
Evaluator-Optimizer Loop (hard cap MAX_EVAL_ITERATIONS = 2)
  ├─ evaluate_rubric() thích nghi + tùy chọn LLM-as-a-Judge gate (use_llm_judge_gate=True trên PR-04)
  ├─ đạt chuẩn -> passed_evaluator (thoát sớm)
  ├─ chưa đạt & iteration < 2 -> Refiner (siết prompt + cap max_per_dim = min_per_dim + 1) -> merge -> re-evaluate
  └─ đạt giới hạn 2 vòng vẫn chưa đạt -> max_iterations_reached (ghi DLQ, trả bản tốt nhất)
```

Các thành phần kỹ thuật chính:
- **Sectioning vs Voting** ([workflow.py](workflow.py)): `run_parallel_sectioning()` (`test_review` ∥ `security_review`) và `run_voting_security()` (`k = 3`, `min_votes = 2`, chấm đúng scope `dimensions=("security",)`).
- **4 chiến lược fan-in:** `fan_in_merge()`, `fan_in_rank()`, `fan_in_vote()`, `fan_in_judge()` với khử trùng `are_findings_duplicate()` (giao `citations[]` chuẩn hóa + Jaccard token overlap).
- **Chấm 1–1 công bằng:** `grade_against_ground_truth()` ghép greedy 1–1 theo số keyword khớp (chặn 1 finding rộng tự thổi phồng `recall`).
- **Đo phương sai lặp:** `summarize_variance()` tính `mean ± std` và `min–max` qua `n = 3` trials trên `PR-04`.
- **Cấu hình đơn giá & nhịp gọi linh hoạt** ([gemini.py](gemini.py)): `get_pricing_info()` đọc bảng tham chiếu theo model (`MODEL_PRICING_USD_PER_1M`) và cho phép ghi đè qua biến môi trường (`GEMINI_INPUT_PRICE_PER_1M`, `GEMINI_OUTPUT_PRICE_PER_1M`, `GEMINI_GAP_SECONDS`).

## Kết quả Chất lượng vs Chi phí (live 4 PR, `gemini-3.5-flash-lite`)

- **Pricing source:** `reference_table` (`\$0.1/\$0.4` per 1M tok) | **Client rate-limit gap:** `4.5s`

| Chế độ | Số PR | Chất lượng TB | Recall TB | Precision TB | Rubric TB | Tokens TB | Chi phí TB | Cost/Defect | API Lat TB | Wait TB | Eff. Parallel | Δ chất lượng | Tỉ lệ tok |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `single_pass` | 4 | 66.9 | 0.562 | 1.0 | 0.725 | 963.2 | \$0.000267 | \$0.000107 | 3.6s | 1.14s | 3.6s | +0.0 | 1.0x |
| `single_then_evaluator` | 1 | 100.0 | 1.0 | 1.0 | 1.0 | 3232.0 | \$0.000834 | \$0.000208 | 5.36s | 0.0s | 5.36s | +33.1 | 3.36x |
| `parallel_sectioning` | 4 | 67.0 | 0.542 | 0.867 | 0.78 | 1496.5 | \$0.000321 | \$0.000128 | 6.91s | 5.71s | 4.73s | +0.1 | 1.55x |
| `parallel_evaluator` | 4 | 75.3 | 0.604 | 0.646 | 0.963 | 4111.2 | \$0.000887 | \$0.000323 | 9.84s | 6.51s | 7.66s | +8.4 | 4.27x |
| `voting_security` | 1 | 62.5 | 0.5 | 1.0 | 0.7 | 1893.0 | \$0.000379 | \$0.000379 | 13.69s | 10.69s | 4.64s | -4.4 | 1.97x |

## Đo phương sai lặp nhiều lượt (`n = 3` trials trên `PR-04`)

| PR | Chế độ | Trials | Quality (mean ± std) | Min–Max | Recall (mean ± std) | Tokens (mean ± std) |
|---|---|---:|---:|---:|---:|---:|
| `PR-04` | `parallel_sectioning` | 3 | `72.27 ± 6.91` | `62.5–77.5` | `0.61 ± 0.08` | `1722.0 ± 211.7` |
| `PR-04` | `single_pass` | 3 | `63.33 ± 1.18` | `62.5–65.0` | `0.5 ± 0.0` | `1031.33 ± 54.37` |

**Điểm rút ra từ thực nghiệm:**
- **Hiệu quả thực tế của song song hóa (`PR-04`, `n = 3`):** `parallel_sectioning` đạt trung bình **`72.27 ± 6.91`** cao hơn rõ so với `single_pass` (**`63.33 ± 1.18`**), đổi lại phương sai lớn hơn do 2 nhánh độc lập cùng dao động.
- **Vòng Evaluator-Refiner thật & giới hạn cứng (`dlq.jsonl`):**
  - `single_then_evaluator` (`PR-01`): `62.5` → **`100.0`** (`recall 0.5 → 1.0`, `rubric 0.7 → 1.0`, `iter = 1`).
  - `parallel_evaluator` trên `PR-01` **chạm thật giới hạn `2/2` vòng lặp** (`w02-eval-47d25079`, `max_iterations_reached`, ghi `dlq.jsonl`).
  - `PR-02`: `62.5` → **`85.0`** (`iter = 1`, `rubric = 1.0`); `PR-03`: `66.2` → **`70.0`** (`iter = 1`, `rubric = 1.0`); `PR-04` (`use_llm_judge_gate=True`): `76.8` → **`80.0`** (`iter = 2`, `rubric = 1.0`).
- **Sectioning vs Voting (`PR-02`):** `voting_security (k=3, min_votes=2)` đạt **precision `1.0`**, `security-only recall = 0.5`, `security rubric = 0.7` (`3/3` votes cho lỗi BOLA/IDOR).
- **LLM-as-a-Judge độc lập (`PR-04`):** `single_pass` = **`4.7/5.0`** (`test_depth=4`), còn `parallel_evaluator` = **`5.0/5.0`** (`test_depth=5`, `security_depth=5`, `actionability=5`).

## Cách chạy
```bash
# Test offline (15 ca, không gọi API)
python -B -m unittest -v test_w02.py

# Chạy live benchmark đầy đủ (4 PR + LLM Judge gate + live Refiner + live Voting + n=3 variance + 2 guard demo)
python -B chay_thu.py
```

## Đối chiếu tiêu chí AIM (`W02`)
- **DoD M7 mục 2 (`met-g7-02`)** (`Builds a parallel or evaluator workflow and measures quality vs cost (W02).`): Phủ đầy đủ *Sectioning*, *Voting*, 4 chiến lược *fan-in* (`merge`/`rank`/`vote`/`judge`), vòng *Evaluator-Refiner* (kèm *LLM-as-a-Judge gate*, `max_per_dim` guard, giới hạn cứng + DLQ), chấm 1–1 công bằng, cấu hình đơn giá theo model/env, và đo **mean ± std** chất lượng vs chi phí.
