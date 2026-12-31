# W02 — Parallel and evaluator workflows

Bài thực hành module **M7 · Workflow (`Workflow & RAG`)** theo case study gốc: **Parallel test and security review** (hệ thống đặt phòng họp BookRoom).

- **Trạng thái:** Đã chạy thật với `gemini-3.5-flash-lite` và pass **14/14** unit test offline. **Chưa push & chưa điền form.**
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
  ├─ chưa đạt & iteration < 2 -> Refiner (LLM) nhận feedback -> merge -> re-evaluate
  └─ đạt giới hạn 2 vòng vẫn chưa đạt -> max_iterations_reached (ghi DLQ, trả bản tốt nhất)
```

Các thành phần kỹ thuật chính trong [workflow.py](workflow.py):
- **Sectioning vs Voting:** `run_parallel_sectioning()` (`test_review` ∥ `security_review`) và `run_voting_security()` (`k = 3`, `min_votes = 2`, chấm đúng scope `dimensions=("security",)`).
- **4 chiến lược fan-in:** `fan_in_merge()`, `fan_in_rank()`, `fan_in_vote()`, `fan_in_judge()` với khử trùng `are_findings_duplicate()` (giao `citations[]` chuẩn hóa + Jaccard token overlap).
- **Chấm 1–1 công bằng:** `grade_against_ground_truth()` ghép greedy 1–1 theo số keyword khớp (chặn 1 finding rộng tự thổi phồng `recall`).
- **Tách bạch độ trễ & chi phí:** tách `api_latency_s`, `wait_s` (do `_rate_lock`), `effective_parallel_latency_s`, cùng `precision_estimate` và `cost_per_defect_usd`.

## Kết quả Chất lượng vs Chi phí (live 4 PR, `gemini-3.5-flash-lite`)

| Chế độ | Số PR | Chất lượng TB | Recall TB | Precision TB | Rubric TB | Tokens TB | Chi phí TB | Cost/Defect | API Lat TB | Wait TB | Eff. Parallel | Δ chất lượng | Tỉ lệ tok |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `single_pass` | 4 | 63.4 | 0.5 | 0.854 | 0.738 | 1002.2 | \$0.000283 | \$0.000126 | 2.2s | 1.9s | 2.2s | +0.0 | 1.0x |
| `single_then_evaluator` | 1 | 100.0 | 1.0 | 1.0 | 1.0 | 3163.0 | \$0.000817 | \$0.000204 | 4.75s | 3.31s | 4.75s | +36.6 | 3.16x |
| `parallel_sectioning` | 4 | 64.5 | 0.5 | 0.838 | 0.778 | 1550.0 | \$0.000342 | \$0.000152 | 2.91s | 6.79s | 1.66s | +1.0 | 1.55x |
| `parallel_evaluator` | 4 | 80.8 | 0.688 | 0.688 | 0.981 | 3667.0 | \$0.000808 | \$0.000269 | 5.12s | 9.66s | 3.86s | +17.3 | 3.66x |
| `voting_security` | 1 | 62.5 | 0.5 | 1.0 | 0.7 | 1954.0 | \$0.000403 | \$0.000403 | 3.65s | 10.89s | 1.28s | -0.9 | 1.95x |

**Điểm nổi bật rút ra từ thực nghiệm:**
- **Đánh đổi chất lượng vs chi phí rõ rệt:** `parallel_evaluator` nâng chất lượng trung bình từ **`63.4` → `80.8`** (`+17.3` điểm, `recall` `0.5` → `0.688`, `rubric` `0.738` → `0.981`) với chi phí tăng **`3.66x`** (`\$0.000126` → `\$0.000269`/lỗi tìm được).
- **Live Evaluator-Refiner + LLM Judge gate:**
  - `PR-01`: `parallel_sectioning` (`43.8`) → `parallel_evaluator` sau `2/2` vòng đạt **`85.0`** (`rubric = 1.0`).
  - `PR-02`: `parallel_sectioning` (`62.5`) → `parallel_evaluator` sau `1` vòng đạt **`84.0`** (`rubric = 0.962`).
  - `PR-03`: thoát sớm ở vòng `1` (`84.0`, không gọi thêm Refiner).
  - `PR-04` (`use_llm_judge_gate=True`): tự động gọi LLM Judge trong vòng lặp và refine đến `iter = 2` (`70.0`, `rubric = 1.0`).
- **Live `single_then_evaluator` (`PR-01`):** từ `quality = 62.5` (`recall = 0.5`, `rubric = 0.7`, `1034` tok) tăng lên **`100.0`** (`recall = 1.0`, `rubric = 1.0`, `3163` tok) chỉ sau `1` vòng lặp.
- **Sectioning vs Voting (`PR-02`):** `voting_security (k=3, min_votes=2)` đạt **precision `1.0`**, `security-only recall = 0.5`, `security rubric = 0.7` (chỉ giữ `1` lỗ hổng đồng thuận `3/3`: IDOR).
- **LLM-as-a-Judge độc lập (`PR-04`):** `single_pass` đạt **`3.7/5.0`** (`test_depth=2`, `security_depth=5`, `actionability=4`), còn `parallel_evaluator` đạt **`4.7/5.0`** (`test_depth=4`, `security_depth=5`, `actionability=5`).
- **Độ trễ thực khi song song:** `effective_parallel_latency_s` của `parallel_sectioning` là **`1.66s`** (nhanh hơn `single_pass` `2.2s`), sau khi tách phần `wait_s` (`6.79s`) do `_rate_lock`.
- **Guard chống vòng lặp vô hạn (`dlq.jsonl`):** ca fault-injection `w02-eval-884c26ae` dừng đúng `2/2` vòng (`max_iterations_reached`), ca `w02-single-f2356d6a` bị chặn ngay ở `input_gate`.

## Cách chạy
```bash
# Test offline (14 ca, không gọi API)
python -B -m unittest -v test_w02.py

# Chạy live benchmark đầy đủ (4 PR + LLM Judge gate + live Refiner + live Voting + 2 guard demo)
python -B chay_thu.py
```

## Đối chiếu tiêu chí AIM (`W02`)
- **DoD M7 mục 2 (`met-g7-02`)** (`Builds a parallel or evaluator workflow and measures quality vs cost (W02).`): Phủ đầy đủ *Sectioning*, *Voting*, 4 chiến lược *fan-in* (`merge`/`rank`/`vote`/`judge`), vòng *Evaluator-Refiner* (kèm *LLM-as-a-Judge gate*), chấm 1–1 công bằng, DLQ và bảng đo chất lượng vs chi phí & độ trễ thực.
