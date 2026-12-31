# W02 — Parallel and evaluator workflows

Bài thực hành module **M7 · Workflow (`Workflow & RAG`)** theo case study gốc: **Parallel test and security review** (hệ thống đặt phòng họp BookRoom).

- **Trạng thái:** Đã chạy thật với `gemini-3.5-flash-lite` và pass **23/23** unit test offline. **Chưa push & chưa điền form.**
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Log chạy:** [log-workflow.md](log-workflow.md) | dữ liệu thô: [run-result.json](run-result.json) | DLQ: [dlq.jsonl](dlq.jsonl)

## Kiến trúc workflow

```text
Input Gate (deterministic)
  └─ fail -> stopped_input_gate (DLQ, không gọi LLM)
  ▼
Sectioning (ThreadPoolExecutor, hard cap max_workers = 2, mỗi nhánh timeout riêng 45s)
  ├─ Branch A: test_review     (chỉ tìm khoảng trống test có bằng chứng trong code) ──┐
  └─ Branch B: security_review (chỉ tìm lỗ hổng bảo mật có bằng chứng trong code)  ──┼─ Hallucination Guard (exact substring citations[])
                                                                                      ▼
                                                                    Fan-in: merge -> đối chiếu chéo 2 nhánh -> rank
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
- **Timeout riêng từng nhánh:** `BRANCH_TIMEOUT_SECONDS`. Nhánh treo bị cắt đúng hạn của nó, nhánh kia vẫn trả kết quả (`completed_partial` + DLQ). Hạn này tính cả retry và backoff.
- **Đối chiếu khi gộp:** `reconcile_findings()` so finding test với finding security cùng trỏ vào một đoạn code: liên kết hai bên, xử lý mâu thuẫn severity (lấy mức cao hơn, ghi lý do), bỏ bản trùng chéo nhánh, nêu tên rủi ro security chưa có test. Kết quả nằm ở trường `reconciliation` và mục 7 của log.
- **Chấm 1–1 công bằng:** `grade_against_ground_truth()` ghép greedy 1–1 theo số keyword khớp (chặn 1 finding rộng tự thổi phồng `recall`).
- **Đo phương sai lặp:** `summarize_variance()` tính `mean ± std` và `min–max` qua `n = 3` trials trên `PR-04`.
- **Cấu hình đơn giá & nhịp gọi linh hoạt** ([gemini.py](gemini.py)): `get_pricing_info()` đọc bảng tham chiếu theo model (`MODEL_PRICING_USD_PER_1M`) và cho phép ghi đè qua biến môi trường (`GEMINI_INPUT_PRICE_PER_1M`, `GEMINI_OUTPUT_PRICE_PER_1M`, `GEMINI_GAP_SECONDS`).

## Kết quả Chất lượng vs Chi phí

Bảng dưới là kết quả lượt chạy thật mới nhất ngày 2026-12-31 (`2026-12-31T07:47:31Z`, 4 PR, `gemini-3.5-flash-lite`) lưu trong [log-workflow.md](log-workflow.md) và [run-result.json](run-result.json), với bộ chấm 1–1 và bảng giá `reference_table` (`\$0.30/\$2.50` per 1M tok).

| Chế độ | Số PR | Lỗi tìm đúng | Precision TB | Chất lượng TB | Tokens TB | Chi phí TB | Cost/Defect | Δ chất lượng | Tỉ lệ tok |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `single_pass` | 4 | 10/18 | 0.792 | 68.1 | 1120.2 | \$0.001937 | \$0.000775 | +0.0 | 1.0x |
| `single_then_evaluator` | 1 | 2/4 | 0.5 | 70.0 | 2457.0 | \$0.003412 | \$0.001706 | +7.5 | 3.12x |
| `parallel_sectioning` | 4 | 8/18 | 0.688 | 62.2 | 1605.2 | \$0.001977 | \$0.000989 | -5.9 | 1.43x |
| `parallel_evaluator` | 4 | 11/18 | 0.588 | 77.2 | 3766.2 | \$0.004431 | \$0.001611 | +9.1 | 3.36x |
| `voting_security` | 1 | 1/2 | 1.0 | 62.5 | 1959.0 | \$0.002126 | \$0.002126 | - | 2.49x |

- PR-04 `parallel_sectioning` (n=3): quality `61.33 ± 4.5` (`55.0–65.0`), recall `0.44 ± 0.08`, tokens `1659.0 ± 5.72`
- PR-04 `single_pass` (n=3): quality `70.83 ± 5.89` (`62.5–75.0`), recall `0.61 ± 0.08`, tokens `1116.0 ± 69.3`
- LLM-as-a-Judge trên PR-04: `single_pass` `4.7/5` (`1139` tok, `\$0.000502`), `parallel_evaluator` `5.0/5` (`1366` tok, `\$0.000551`).

**Điểm rút ra:**
- **Chạy song song chưa cho thấy lợi ích về chất lượng ở lượt này:** `parallel_sectioning` tìm đúng 8/18 lỗi, `single_pass` tìm đúng 10/18, trong khi tốn 1,43 lần token. Trên PR-04 với 3 lần lặp, `single_pass` đạt chất lượng TB cao hơn (`70.83 ± 5.89` so với `61.33 ± 4.5`).
- **Vòng Evaluator-Refiner** nâng điểm chất lượng từ 62,2 lên 77,2 (`+9.1` so với baseline) và tìm thêm được 1 lỗi so với `single_pass` (11/18 vs 10/18), nhưng precision giảm còn 0,588 và tốn 3,36 lần token (`\$0.004431` vs `\$0.001937`).
- **`single_then_evaluator` (+7,5)** chỉ chạy trên 1 PR (`PR-02`, chọn vì baseline yếu nhất, rubric `0.7 -> 1.0`, recall giữ nguyên `0.5`), nên là minh chứng vòng lặp hoạt động chứ không phải kết luận chung.
- **`voting_security`** chỉ chấm phần security trên 1 PR nên không so Δ với baseline.
- **Lựa chọn hiện tại:** dùng `single_pass` cho PR nhỏ; chỉ bật các chế độ còn lại khi cần độ phủ tối đa và chấp nhận chi phí gấp ~3,4 lần. Cần thêm PR và số lần lặp trước khi kết luận chắc hơn.

**Giới hạn của phép đo:** 4 PR với 18 lỗi cài sẵn. `grader-labels.json` có 45 finding gán nhãn tay và bộ chấm khớp cả 45, nhưng từ khóa được chỉnh trên chính tập này và nhãn do Claude gán, cần người review lại. `min_per_dim` trong `changes.json` bằng đúng số lỗi cài sẵn mỗi nhánh, nên rubric đang biết trước cần bao nhiêu finding.

## Cách chạy
```bash
# Test offline (23 ca, không gọi API)
python -B -m unittest -v test_w02.py

# Chấm lại lượt chạy đã lưu (không gọi API)
python -B cham_lai.py

# Chạy live benchmark đầy đủ (4 PR + LLM Judge gate + live Refiner + live Voting + n=3 variance + 2 guard demo)
python -B chay_thu.py
```

## Đối chiếu tiêu chí AIM (`W02`)
- **Cần nộp** (`Link workflow song song và rubric, kèm kết quả đã gộp`): `workflow.py` (`run_parallel_sectioning`, `evaluate_rubric`), kết quả đã gộp ở mục 7 của `log-workflow.md` sau khi chạy lại `chay_thu.py`.
- **`c0`** (`Mỗi nhánh có timeout riêng`): `BRANCH_TIMEOUT_SECONDS`, kiểm bằng `test_each_branch_has_own_timeout`.
- **`c1`** (`Bước gộp có đối chiếu, không chỉ nối kết quả`): `reconcile_findings()`, kiểm bằng hai test `test_reconcile_*`.
- **DoD M7 mục 2 (`met-g7-02`)** (`Builds a parallel or evaluator workflow and measures quality vs cost (W02).`): Phủ đầy đủ *Sectioning*, *Voting*, 4 chiến lược *fan-in* (`merge`/`rank`/`vote`/`judge`), vòng *Evaluator-Refiner* (kèm *LLM-as-a-Judge gate*, `max_per_dim` guard, giới hạn cứng + DLQ), chấm 1–1 công bằng, cấu hình đơn giá theo model/env, và đo **mean ± std** chất lượng vs chi phí.
