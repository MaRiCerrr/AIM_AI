# Đề bài W02 — Parallel and evaluator workflows

- **Module:** M7 · Workflow (`Workflow & RAG`)
- **Mô tả gốc (`/roadmap?item=31#item-31`):** Chạy các nhánh độc lập rồi gộp và chấm theo rubric. Bài mẫu: review test và bảo mật song song.
- **Cần nộp:** Link workflow song song và rubric, kèm kết quả đã gộp.
- **Tự kiểm:** `c0` Mỗi nhánh có timeout riêng. `c1` Bước gộp có đối chiếu, không chỉ nối kết quả.
- **DoD liên quan:** `met-g7-02` — `Builds a parallel or evaluator workflow and measures quality vs cost (W02).`
- **Case study gốc:** *Parallel test and security review* (hệ thống đặt phòng họp BookRoom)
- **Kiến thức trọng tâm:**
  - *Sectioning* (chia tác vụ khác nhau chạy song song: `test_review` ∥ `security_review`) vs *Voting* (chạy lặp cùng tác vụ nhiều lần lấy đồng thuận).
  - Các chiến lược *fan-in*: `merge`, `rank`, `vote`, `judge` (+ *LLM-as-a-Judge* độc lập).
  - *Evaluator-optimizer loop* kiểm tra output theo rubric thích nghi theo độ phức tạp PR, có giới hạn vòng lặp cứng và theo dõi chi phí.
- **Yêu cầu Evaluation gateway · Workflow (M7):**
  - *Infinite-loop guard:* giới hạn cứng `MAX_EVAL_ITERATIONS = 2`, timeout toàn lượt `120s`, ghi `dlq.jsonl` khi vượt giới hạn.
  - *Hallucination guard:* mọi finding bắt buộc có `citations[]` là substring nguyên văn trong code nguồn (lọc tự động).
  - *Max-retries policy:* chỉ retry lỗi tạm thời tối đa 3 lần với exponential backoff + jitter.

## Mục tiêu thực nghiệm
So sánh định lượng **chất lượng (recall + precision) vs chi phí (`cost_usd`, `cost_per_defect_usd`) và độ trễ thực (`api_latency_s`, `wait_s`, `effective_parallel_latency_s`)** trên **4 PR BookRoom** (`changes.json`, gồm cả `PR-04` webhook hoàn tiền phức tạp 6 lỗi cài sẵn):
1. `single_pass` (Baseline): 1 lượt gọi LLM làm cả test review và security review.
2. `single_then_evaluator`: minh chứng live vòng lặp Refiner nâng cấp bản `single_pass` yếu nhất.
3. `parallel_sectioning`: 2 nhánh độc lập chạy song song (`max_workers = 2`), sau đó `fan_in_merge` + `fan_in_rank` (khử trùng ngữ nghĩa + citation).
4. `parallel_evaluator`: dùng bản nháp `parallel_sectioning`, chấm rubric thích nghi; thoát sớm nếu đạt `>= 0.85` (tối đa 2 vòng).
5. `voting_security`: chạy lặp `k = 3` mẫu bảo mật song song + `fan_in_vote(min_votes=2)` để đối chiếu trực tiếp *Sectioning vs Voting*.
