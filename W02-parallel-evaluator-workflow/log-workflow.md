# Log chạy W02 — Parallel & Evaluator Workflows (bản hoàn thiện)

- **Thời điểm:** `2026-12-31T07:47:31+00:00`
- **Model:** `gemini-3.5-flash-lite` | **Pricing source:** `reference_table` (`$0.3/$2.5` per 1M tok) | **Client rate-limit gap:** `4.5s`
- **Timeout riêng từng nhánh:** `{'test_review': 45.0, 'security_review': 45.0}` | toàn lượt `120.0s`
- **Ngưỡng rubric evaluator:** `0.85` | **Giới hạn vòng lặp cứng:** `MAX_EVAL_ITERATIONS = 2`

## 1. Bảng so sánh Chất lượng vs Chi phí (live 4 PR)

| Chế độ | Số PR | Chất lượng TB | Lỗi tìm đúng | Recall TB | Precision TB | Rubric TB | Tokens TB | Chi phí TB | Cost/Defect | API Lat TB | Wait TB | Eff. Parallel | Δ chất lượng | Tỉ lệ tok |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `single_pass` | 4 | 68.1 | 10/18 | 0.542 | 0.792 | 0.825 | 1120.2 | $0.001937 | $0.000775 | 5.33s | 0.22s | 5.33s | +0.0 | 1.0x |
| `single_then_evaluator` | 1 | 70.0 | 2/4 | 0.5 | 0.5 | 1.0 | 2457.0 | $0.003412 | $0.001706 | 7.52s | 0.47s | 7.52s | +7.5 | 3.12x |
| `parallel_sectioning` | 4 | 62.2 | 8/18 | 0.458 | 0.688 | 0.79 | 1605.2 | $0.001977 | $0.000989 | 6.78s | 4.96s | 4.23s | -5.9 | 1.43x |
| `parallel_evaluator` | 4 | 77.2 | 11/18 | 0.625 | 0.588 | 0.99 | 3766.2 | $0.004431 | $0.001611 | 11.0s | 6.05s | 8.46s | +9.1 | 3.36x |
| `voting_security` | 1 | 62.5 | 1/2 | 0.5 | 1.0 | 0.7 | 1959.0 | $0.002126 | $0.002126 | 9.43s | 4.5s | 4.42s | - | 2.49x |

## 2. Minh chứng live vòng lặp Evaluator-Refiner (`single_then_evaluator` trên PR-02)

- **Trước Refiner (`w02-single-124bd74f`):** status=`completed`, findings=`2`, rubric=`0.7` (passed=False), quality=`62.5`, recall=`0.5`, tokens=`788`.
- **Sau Refiner (`w02-eval-96ade250`):** status=`passed_evaluator`, iterations=`1/2`, findings=`4`, rubric=`1.0` (passed=True), quality=`70.0`, recall=`0.5`, tokens=`2457` (tăng `+1669` tok).

## 3. Minh chứng live Sectioning vs Voting (`voting_security` k=3, min_votes=2 trên PR-02)

- **Run ID:** `w02-vote-a68c0e77` | status=`completed` | tokens=`1959` | cost=`$0.002126` | API lat=`9.43s` | wait=`4.5s` | eff. parallel=`4.42s`.
- **Số phát hiện đồng thuận (>=2/3 mẫu):** `1` | security-only recall=`0.5` | security rubric=`0.7`.
  - [3/3 votes] `critical` — Broken Object Level Authorization (BOLA)

## 4. So sánh LLM-as-a-Judge độc lập trên PR-04 (độ sâu & actionability, thang 1–5)

| Bản review | Test depth | Security depth | Actionability | Overall | Shallow findings | Tokens |
|---|---:|---:|---:|---:|---|---:|
| `PR-04 single_pass` | 4 | 5 | 5 | 4.7 | Không | 1139 |
| `PR-04 parallel_evaluator` | 5 | 5 | 5 | 5.0 | Không | 1366 |

## 5. Chi tiết từng lần chạy

| Run ID | PR | Chế độ | Trạng thái | Kept/Drop | Recall | Prec. | Rubric | Iter | Tokens | API/Wait | DLQ |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| `w02-single-0451333e` | `PR-01` | `single_pass` | `completed` | 4/0 | 0.5 | 0.5 | 1.0 | 0 | 1412 | 6.47s/0.0s | Không |
| `w02-par-02e4bf48` | `PR-01` | `parallel_sectioning` | `completed` | 1/0 | 0.25 | 1.0 | 0.55 | 0 | 1321 | 5.19s/4.5s | Không |
| `w02-eval-3402d7bf` | `PR-01` | `parallel_evaluator` | `passed_evaluator` | 4/0 | 0.75 | 0.75 | 1.0 | 2 | 4295 | 13.3s/5.16s | Không |
| `w02-single-124bd74f` | `PR-02` | `single_pass` | `completed` | 2/0 | 0.5 | 1.0 | 0.7 | 0 | 788 | 2.66s/0.42s | Không |
| `w02-par-22c14578` | `PR-02` | `parallel_sectioning` | `completed` | 4/0 | 0.75 | 0.75 | 0.85 | 0 | 1670 | 9.0s/6.34s | Không |
| `w02-eval-c170f114` | `PR-02` | `parallel_evaluator` | `passed_evaluator` | 5/0 | 0.75 | 0.6 | 1.0 | 1 | 3840 | 14.91s/6.56s | Không |
| `w02-single-f42c6e75` | `PR-03` | `single_pass` | `completed` | 3/0 | 0.5 | 0.667 | 0.8 | 0 | 1116 | 6.34s/0.0s | Không |
| `w02-par-797a01cf` | `PR-03` | `parallel_sectioning` | `completed` | 4/0 | 0.5 | 0.5 | 0.962 | 0 | 1778 | 8.67s/4.5s | Không |
| `w02-eval-6f4ba181` | `PR-03` | `parallel_evaluator` | `passed_evaluator` | 4/0 | 0.5 | 0.5 | 0.962 | 1 | 1778 | 8.67s/4.5s | Không |
| `w02-single-e9bd8c72` | `PR-04` | `single_pass` | `completed` | 4/0 | 0.667 | 1.0 | 0.8 | 0 | 1165 | 5.84s/0.47s | Không |
| `w02-par-642e4ed3` | `PR-04` | `parallel_sectioning` | `completed` | 4/0 | 0.333 | 0.5 | 0.8 | 0 | 1652 | 4.27s/4.5s | Không |
| `w02-eval-9dbb375f` | `PR-04` | `parallel_evaluator` | `passed_evaluator` | 6/0 | 0.5 | 0.5 | 1.0 | 2 | 5152 | 7.13s/7.98s | Không |
| `w02-eval-96ade250` | `PR-02` | `single_then_evaluator` | `passed_evaluator` | 4/0 | 0.5 | 0.5 | 1.0 | 1 | 2457 | 7.52s/0.47s | Không |
| `w02-vote-a68c0e77` | `PR-02` | `voting_security` | `completed` | 1/0 | 0.5 | 1.0 | 0.7 | 0 | 1959 | 9.43s/4.5s | Không |
| `w02-single-dc2f9679` | `PR-04` | `single_pass` | `completed` | 3/0 | 0.5 | 1.0 | 0.7 | 0 | 1018 | 2.42s/3.45s | Không |
| `w02-par-fcc2d0dd` | `PR-04` | `parallel_sectioning` | `completed` | 4/0 | 0.5 | 0.75 | 0.762 | 0 | 1666 | 5.27s/6.58s | Không |
| `w02-single-9db6df10` | `PR-04` | `single_pass` | `completed` | 4/0 | 0.667 | 1.0 | 0.8 | 0 | 1165 | 2.78s/0.81s | Không |
| `w02-par-c7bb13fe` | `PR-04` | `parallel_sectioning` | `completed` | 4/0 | 0.5 | 0.75 | 0.8 | 0 | 1659 | 6.22s/6.22s | Không |
| `w02-eval-82fd8ba0` | `PR-01` | `parallel_evaluator` | `max_iterations_reached` | 2/0 | 0.5 | 1.0 | 0.7 | 2 | 1080 | 0.02s/0.0s | Có |
| `w02-single-a2a5bd3d` | `PR-BAD` | `single_pass` | `stopped_input_gate` | 0/0 | - | - | - | 0 | 0 | 0.0s/0.0s | Có |

## 6. Đo phương sai lặp nhiều lượt (`n = 3` trials trên PR-04)

| PR | Chế độ | Trials | Quality (mean ± std) | Min–Max | Recall (mean ± std) | Tokens (mean ± std) |
|---|---|---:|---:|---:|---:|---:|
| `PR-04` | `parallel_sectioning` | 3 | 61.33 ± 4.5 | 55.0–65.0 | 0.44 ± 0.08 | 1659.0 ± 5.72 |
| `PR-04` | `single_pass` | 3 | 70.83 ± 5.89 | 62.5–75.0 | 0.61 ± 0.08 | 1116.0 ± 69.3 |

## 7. Kết quả đã gộp và đối chiếu chéo 2 nhánh (`parallel_sectioning`)

### `PR-01` (`w02-par-02e4bf48`)
- `S1` [security/critical] SQL Injection trong câu lệnh SELECT
- **Rủi ro chưa có test tương ứng:** `S1` SQL Injection trong câu lệnh SELECT

### `PR-02` (`w02-par-22c14578`)
- `T3` [test/high] Thiếu kiểm thử kịch bản hủy đặt phòng thành công (liên quan: S1)
- `S1` [security/high] Broken Object Level Authorization (BOLA) (liên quan: T1, T2, T3)
- `T2` [test/high] Thiếu kiểm thử kịch bản booking_id không tồn tại (liên quan: S1)
- `T1` [test/high] Thiếu kiểm thử kịch bản người dùng cố hủy booking của người dùng khác (liên quan: S1)
- **Mâu thuẫn mức độ:** `T2` medium -> high (so với S1). Hai nhánh đánh mức độ khác nhau cho cùng đoạn code, lấy mức cao hơn.
- **Mâu thuẫn mức độ:** `T3` medium -> high (so với S1). Hai nhánh đánh mức độ khác nhau cho cùng đoạn code, lấy mức cao hơn.

### `PR-03` (`w02-par-797a01cf`)
- `S1` [security/high] Thiếu xác thực quyền hủy lịch họp qua liên kết trực tiếp
- `T1` [test/high] Thiếu kiểm thử cho trạng thái booking cần loại trừ (liên quan: S2)
- `T2` [test/medium] Thiếu kiểm thử xử lý ngoại lệ khi gửi email thất bại
- `S2` [security/medium] Thiếu kiểm tra trạng thái booking trước khi gửi email nhắc nhở (liên quan: T1)
- **Rủi ro chưa có test tương ứng:** `S1` Thiếu xác thực quyền hủy lịch họp qua liên kết trực tiếp

### `PR-04` (`w02-par-642e4ed3`)
- `S1` [security/critical] SQL Injection vulnerability (liên quan: T3)
- `T3` [test/critical] Thiếu kiểm thử cho sự kiện yêu cầu hoàn tiền (liên quan: S1)
- `T1` [test/high] Thiếu kiểm thử cho sự kiện thanh toán thành công
- `T2` [test/medium] Thiếu kiểm thử cho sự kiện webhook không xác định
- **Mâu thuẫn mức độ:** `T3` high -> critical (so với S1). Hai nhánh đánh mức độ khác nhau cho cùng đoạn code, lấy mức cao hơn.

### `PR-04` (`w02-par-fcc2d0dd`)
- `S1` [security/critical] Lỗ hổng SQL Injection qua chuỗi f-string
- `T2` [test/high] Thiếu kiểm thử trường hợp payload thiếu trường bắt buộc
- `T1` [test/high] Thiếu kiểm thử cho sự kiện không khớp (unhandled event)
- `S2` [security/high] Thiếu xác thực webhook (Webhook Signature Verification)
- **Rủi ro chưa có test tương ứng:** `S1` Lỗ hổng SQL Injection qua chuỗi f-string
- **Rủi ro chưa có test tương ứng:** `S2` Thiếu xác thực webhook (Webhook Signature Verification)

### `PR-04` (`w02-par-c7bb13fe`)
- `S1` [security/critical] SQL Injection vulnerability
- `S2` [security/high] Missing Webhook Authentication/Signature Verification
- `T1` [test/high] Thiếu kịch bản kiểm thử cho sự kiện không khớp (unhandled event)
- `T2` [test/medium] Thiếu kiểm thử khi thiếu trường amount trong sự kiện hoàn tiền
- **Rủi ro chưa có test tương ứng:** `S1` SQL Injection vulnerability
- **Rủi ro chưa có test tương ứng:** `S2` Missing Webhook Authentication/Signature Verification


## 8. Ghi nhận DLQ (`dlq.jsonl`)

- `w02-eval-82fd8ba0` | `PR-01` | stage=`evaluator_loop_cap` | `Đạt giới hạn 2 vòng lặp nhưng chưa đạt điều kiện rubric (Thiếu độ phủ kiểm thử: mới có 1/2 test gap cụ thể.; Thiếu độ phủ bảo mật: mới có 1/2 rủi ro security cụ thể.)`
- `w02-single-a2a5bd3d` | `PR-BAD` | stage=`input_gate` | `['Thiếu trường bắt buộc: title', 'Thiếu trường bắt buộc: code']`
