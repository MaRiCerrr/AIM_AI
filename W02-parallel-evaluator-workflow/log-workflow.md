# Log chạy W02 — Parallel & Evaluator Workflows (bản hoàn thiện)

- **Thời điểm:** `2026-12-31T06:57:52+00:00`
- **Model:** `gemini-3.5-flash-lite` | **Pricing source:** `reference_table` (`$0.1/$0.4` per 1M tok) | **Client rate-limit gap:** `4.5s`
- **Ngưỡng rubric evaluator:** `0.85` | **Giới hạn vòng lặp cứng:** `MAX_EVAL_ITERATIONS = 2`

## 1. Bảng so sánh Chất lượng vs Chi phí (live 4 PR)

| Chế độ | Số PR | Chất lượng TB | Recall TB | Precision TB | Rubric TB | Tokens TB | Chi phí TB | Cost/Defect | API Lat TB | Wait TB | Eff. Parallel | Δ chất lượng | Tỉ lệ tok |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `single_pass` | 4 | 66.9 | 0.562 | 1.0 | 0.725 | 963.2 | $0.000267 | $0.000107 | 3.6s | 1.14s | 3.6s | +0.0 | 1.0x |
| `single_then_evaluator` | 1 | 100.0 | 1.0 | 1.0 | 1.0 | 3232.0 | $0.000834 | $0.000208 | 5.36s | 0.0s | 5.36s | +33.1 | 3.36x |
| `parallel_sectioning` | 4 | 67.0 | 0.542 | 0.867 | 0.78 | 1496.5 | $0.000321 | $0.000128 | 6.91s | 5.71s | 4.73s | +0.1 | 1.55x |
| `parallel_evaluator` | 4 | 75.3 | 0.604 | 0.646 | 0.963 | 4111.2 | $0.000887 | $0.000323 | 9.84s | 6.51s | 7.66s | +8.4 | 4.27x |
| `voting_security` | 1 | 62.5 | 0.5 | 1.0 | 0.7 | 1893.0 | $0.000379 | $0.000379 | 13.69s | 10.69s | 4.64s | -4.4 | 1.97x |

## 2. Minh chứng live vòng lặp Evaluator-Refiner (`single_then_evaluator` trên PR-01)

- **Trước Refiner (`w02-single-82a7f66b`):** status=`completed`, findings=`2`, rubric=`0.7` (passed=False), quality=`62.5`, recall=`0.5`, tokens=`1030`.
- **Sau Refiner (`w02-eval-566f350d`):** status=`passed_evaluator`, iterations=`1/2`, findings=`4`, rubric=`1.0` (passed=True), quality=`100.0`, recall=`1.0`, tokens=`3232` (tăng `+2202` tok).

## 3. Minh chứng live Sectioning vs Voting (`voting_security` k=3, min_votes=2 trên PR-02)

- **Run ID:** `w02-vote-8aeb50d2` | status=`completed` | tokens=`1893` | cost=`$0.000379` | API lat=`13.69s` | wait=`10.69s` | eff. parallel=`4.64s`.
- **Số phát hiện đồng thuận (>=2/3 mẫu):** `1` | security-only recall=`0.5` | security rubric=`0.7`.
  - [3/3 votes] `critical` — Broken Object Level Authorization (BOLA)

## 4. So sánh LLM-as-a-Judge độc lập trên PR-04 (độ sâu & actionability, thang 1–5)

| Bản review | Test depth | Security depth | Actionability | Overall | Shallow findings | Tokens |
|---|---:|---:|---:|---:|---|---:|
| `PR-04 single_pass` | 4 | 5 | 5 | 4.7 | Không | 999 |
| `PR-04 parallel_evaluator` | 5 | 5 | 5 | 5.0 | Không | 1477 |

## 5. Chi tiết từng lần chạy

| Run ID | PR | Chế độ | Trạng thái | Kept/Drop | Recall | Prec. | Rubric | Iter | Tokens | API/Wait | DLQ |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| `w02-single-82a7f66b` | `PR-01` | `single_pass` | `completed` | 2/0 | 0.5 | 1.0 | 0.7 | 0 | 1030 | 2.55s/0.0s | Không |
| `w02-par-651a0c5b` | `PR-01` | `parallel_sectioning` | `completed` | 2/0 | 0.5 | 1.0 | 0.7 | 0 | 1336 | 5.02s/6.44s | Không |
| `w02-eval-47d25079` | `PR-01` | `parallel_evaluator` | `max_iterations_reached` | 3/0 | 0.5 | 0.667 | 0.85 | 2 | 4500 | 9.36s/9.05s | Có |
| `w02-single-5545bb19` | `PR-02` | `single_pass` | `completed` | 2/0 | 0.5 | 1.0 | 0.7 | 0 | 782 | 1.62s/2.17s | Không |
| `w02-par-a4c4a789` | `PR-02` | `parallel_sectioning` | `completed` | 2/0 | 0.5 | 1.0 | 0.7 | 0 | 1288 | 8.27s/7.38s | Không |
| `w02-eval-8b50f510` | `PR-02` | `parallel_evaluator` | `passed_evaluator` | 4/0 | 0.75 | 0.75 | 1.0 | 1 | 2915 | 10.85s/7.91s | Không |
| `w02-single-4570993d` | `PR-03` | `single_pass` | `completed` | 3/0 | 0.75 | 1.0 | 0.8 | 0 | 1043 | 4.77s/0.0s | Không |
| `w02-par-2634a922` | `PR-03` | `parallel_sectioning` | `completed` | 3/0 | 0.5 | 0.667 | 0.85 | 0 | 1542 | 7.58s/4.5s | Không |
| `w02-eval-472a11ca` | `PR-03` | `parallel_evaluator` | `passed_evaluator` | 4/0 | 0.5 | 0.5 | 1.0 | 1 | 3357 | 9.7s/4.5s | Không |
| `w02-single-7010d4ac` | `PR-04` | `single_pass` | `completed` | 3/0 | 0.5 | 1.0 | 0.7 | 0 | 998 | 5.45s/2.38s | Không |
| `w02-par-ba6c9f77` | `PR-04` | `parallel_sectioning` | `completed` | 5/0 | 0.667 | 0.8 | 0.87 | 0 | 1820 | 6.77s/4.5s | Không |
| `w02-eval-18987f72` | `PR-04` | `parallel_evaluator` | `passed_evaluator` | 6/0 | 0.667 | 0.667 | 1.0 | 2 | 5673 | 9.46s/4.59s | Không |
| `w02-eval-566f350d` | `PR-01` | `single_then_evaluator` | `passed_evaluator` | 4/0 | 1.0 | 1.0 | 1.0 | 1 | 3232 | 5.36s/0.0s | Không |
| `w02-vote-8aeb50d2` | `PR-02` | `voting_security` | `completed` | 1/0 | 0.5 | 1.0 | 0.7 | 0 | 1893 | 13.69s/10.69s | Không |
| `w02-single-747e2d0d` | `PR-04` | `single_pass` | `completed` | 4/0 | 0.5 | 0.75 | 0.8 | 0 | 1108 | 2.67s/0.0s | Không |
| `w02-par-3c51863b` | `PR-04` | `parallel_sectioning` | `completed` | 5/0 | 0.667 | 0.8 | 0.9 | 0 | 1918 | 9.02s/6.3s | Không |
| `w02-single-055f5f12` | `PR-04` | `single_pass` | `completed` | 3/0 | 0.5 | 1.0 | 0.7 | 0 | 988 | 2.19s/1.23s | Không |
| `w02-par-57cadd0f` | `PR-04` | `parallel_sectioning` | `completed` | 3/0 | 0.5 | 1.0 | 0.7 | 0 | 1428 | 8.83s/6.81s | Không |
| `w02-eval-30489964` | `PR-01` | `parallel_evaluator` | `max_iterations_reached` | 2/0 | 0.5 | 1.0 | 0.7 | 2 | 1080 | 0.0s/0.0s | Có |
| `w02-single-384f3646` | `PR-BAD` | `single_pass` | `stopped_input_gate` | 0/0 | - | - | - | 0 | 0 | 0.0s/0.0s | Có |

## 6. Đo phương sai lặp nhiều lượt (`n = 3` trials trên PR-04)

| PR | Chế độ | Trials | Quality (mean ± std) | Min–Max | Recall (mean ± std) | Tokens (mean ± std) |
|---|---|---:|---:|---:|---:|---:|
| `PR-04` | `parallel_sectioning` | 3 | 72.27 ± 6.91 | 62.5–77.5 | 0.61 ± 0.08 | 1722.0 ± 211.7 |
| `PR-04` | `single_pass` | 3 | 63.33 ± 1.18 | 62.5–65.0 | 0.5 ± 0.0 | 1031.33 ± 54.37 |

## 7. Ghi nhận DLQ (`dlq.jsonl`)

- `w02-eval-47d25079` | `PR-01` | stage=`evaluator_loop_cap` | `Đạt giới hạn 2 vòng lặp nhưng rubric vẫn 0.85 < 0.85`
- `w02-eval-30489964` | `PR-01` | stage=`evaluator_loop_cap` | `Đạt giới hạn 2 vòng lặp nhưng rubric vẫn 0.7 < 0.85`
- `w02-single-384f3646` | `PR-BAD` | stage=`input_gate` | `['Thiếu trường bắt buộc: title', 'Thiếu trường bắt buộc: code']`
