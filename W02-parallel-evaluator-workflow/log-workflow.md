# Log chạy W02 — Parallel & Evaluator Workflows (bản nâng cấp)

- **Thời điểm:** `2026-12-31T04:53:17+00:00`
- **Model:** `gemini-3.5-flash-lite`
- **Ngưỡng rubric evaluator:** `0.85` | **Giới hạn vòng lặp cứng:** `MAX_EVAL_ITERATIONS = 2`

## 1. Bảng so sánh Chất lượng vs Chi phí (live 4 PR)

| Chế độ | Số PR | Chất lượng TB | Recall TB | Precision TB | Rubric TB | Tokens TB | Chi phí TB | Cost/Defect | API Lat TB | Wait TB | Eff. Parallel | Δ chất lượng | Tỉ lệ tok |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `single_pass` | 4 | 63.4 | 0.5 | 0.854 | 0.738 | 1002.2 | $0.000283 | $0.000126 | 2.2s | 1.9s | 2.2s | +0.0 | 1.0x |
| `single_then_evaluator` | 1 | 100.0 | 1.0 | 1.0 | 1.0 | 3163.0 | $0.000817 | $0.000204 | 4.75s | 3.31s | 4.75s | +36.6 | 3.16x |
| `parallel_sectioning` | 4 | 64.5 | 0.5 | 0.838 | 0.778 | 1550.0 | $0.000342 | $0.000152 | 2.91s | 6.79s | 1.66s | +1.0 | 1.55x |
| `parallel_evaluator` | 4 | 80.8 | 0.688 | 0.688 | 0.981 | 3667.0 | $0.000808 | $0.000269 | 5.12s | 9.66s | 3.86s | +17.3 | 3.66x |
| `voting_security` | 1 | 62.5 | 0.5 | 1.0 | 0.7 | 1954.0 | $0.000403 | $0.000403 | 3.65s | 10.89s | 1.28s | -0.9 | 1.95x |

## 2. Minh chứng live vòng lặp Evaluator-Refiner (`single_then_evaluator` trên PR-01)

- **Trước Refiner (`w02-single-cec55946`):** status=`completed`, findings=`2`, rubric=`0.7` (passed=False), quality=`62.5`, recall=`0.5`, tokens=`1034`.
- **Sau Refiner (`w02-eval-32e98f44`):** status=`passed_evaluator`, iterations=`1/2`, findings=`4`, rubric=`1.0` (passed=True), quality=`100.0`, recall=`1.0`, tokens=`3163` (tăng `+2129` tok).

## 3. Minh chứng live Sectioning vs Voting (`voting_security` k=3, min_votes=2 trên PR-02)

- **Run ID:** `w02-vote-caf8b21b` | status=`completed` | tokens=`1954` | cost=`$0.000403` | API lat=`3.65s` | wait=`10.89s` | eff. parallel=`1.28s`.
- **Số phát hiện đồng thuận (>=2/3 mẫu):** `1` | security-only recall=`0.5` | security rubric=`0.7`.
  - [3/3 votes] `critical` — Thiếu kiểm tra quyền sở hữu booking (Insecure Direct Object Reference - IDOR)

## 4. So sánh LLM-as-a-Judge độc lập trên PR-04 (độ sâu & actionability, thang 1–5)

| Bản review | Test depth | Security depth | Actionability | Overall | Shallow findings | Tokens |
|---|---:|---:|---:|---:|---|---:|
| `PR-04 single_pass` | 2 | 5 | 4 | 3.7 | Không | 1093 |
| `PR-04 parallel_evaluator` | 4 | 5 | 5 | 4.7 | Không | 1364 |

## 5. Chi tiết từng lần chạy

| Run ID | PR | Chế độ | Trạng thái | Kept/Drop | Recall | Prec. | Rubric | Iter | Tokens | API/Wait | DLQ |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| `w02-single-cec55946` | `PR-01` | `single_pass` | `completed` | 2/0 | 0.5 | 1.0 | 0.7 | 0 | 1034 | 2.14s/0.0s | Không |
| `w02-par-472d90d1` | `PR-01` | `parallel_sectioning` | `completed` | 1/0 | 0.25 | 1.0 | 0.55 | 0 | 1329 | 2.33s/6.83s | Không |
| `w02-eval-09cba1b7` | `PR-01` | `parallel_evaluator` | `passed_evaluator` | 4/0 | 0.75 | 0.75 | 1.0 | 2 | 4683 | 6.82s/11.91s | Không |
| `w02-single-f8fc4dc3` | `PR-02` | `single_pass` | `completed` | 2/0 | 0.5 | 1.0 | 0.7 | 0 | 776 | 1.66s/2.34s | Không |
| `w02-par-39f20255` | `PR-02` | `parallel_sectioning` | `completed` | 2/0 | 0.5 | 1.0 | 0.7 | 0 | 1274 | 2.22s/7.34s | Không |
| `w02-eval-598b585e` | `PR-02` | `parallel_evaluator` | `passed_evaluator` | 4/0 | 0.75 | 0.75 | 0.962 | 1 | 2789 | 4.22s/10.7s | Không |
| `w02-single-901884a7` | `PR-03` | `single_pass` | `completed` | 3/0 | 0.5 | 0.667 | 0.75 | 0 | 1075 | 2.74s/2.5s | Không |
| `w02-par-da017b23` | `PR-03` | `parallel_sectioning` | `completed` | 4/0 | 0.75 | 0.75 | 0.962 | 0 | 1773 | 3.83s/6.26s | Không |
| `w02-eval-952316d7` | `PR-03` | `parallel_evaluator` | `passed_evaluator` | 4/0 | 0.75 | 0.75 | 0.962 | 1 | 1773 | 3.83s/6.26s | Không |
| `w02-single-cceaeb03` | `PR-04` | `single_pass` | `completed` | 4/0 | 0.5 | 0.75 | 0.8 | 0 | 1124 | 2.24s/2.76s | Không |
| `w02-par-511229d9` | `PR-04` | `parallel_sectioning` | `completed` | 5/0 | 0.5 | 0.6 | 0.9 | 0 | 1824 | 3.27s/6.75s | Không |
| `w02-eval-095b6c8b` | `PR-04` | `parallel_evaluator` | `passed_evaluator` | 6/0 | 0.5 | 0.5 | 1.0 | 2 | 5423 | 5.6s/9.78s | Không |
| `w02-eval-32e98f44` | `PR-01` | `single_then_evaluator` | `passed_evaluator` | 4/0 | 1.0 | 1.0 | 1.0 | 1 | 3163 | 4.75s/3.31s | Không |
| `w02-vote-caf8b21b` | `PR-02` | `voting_security` | `completed` | 1/0 | 0.5 | 1.0 | 0.7 | 0 | 1954 | 3.65s/10.89s | Không |
| `w02-eval-884c26ae` | `PR-01` | `parallel_evaluator` | `max_iterations_reached` | 2/0 | 0.5 | 1.0 | 0.7 | 2 | 1080 | 0.0s/0.0s | Có |
| `w02-single-f2356d6a` | `PR-BAD` | `single_pass` | `stopped_input_gate` | 0/0 | - | - | - | 0 | 0 | 0.0s/0.0s | Có |

## 6. Ghi nhận DLQ (`dlq.jsonl`)

- `w02-eval-884c26ae` | `PR-01` | stage=`evaluator_loop_cap` | `Đạt giới hạn 2 vòng lặp nhưng rubric vẫn 0.7 < 0.85`
- `w02-single-f2356d6a` | `PR-BAD` | stage=`input_gate` | `['Thiếu trường bắt buộc: title', 'Thiếu trường bắt buộc: code']`
