# Log chạy thật O03 — Evaluator & Aggregation

## 1. Kiểm thử hồi quy evaluator (30 mẫu tham chiếu nội bộ — chưa phải nhãn người chấm thật cho AG 12)
- **Số mẫu:** `30`
- **MAE:** `1.463` (thang 0..10)
- **Pearson r:** `0.972`
- **Pass/Fail agreement:** `100.0%` (`30/30`)

## 2. Vòng chấm & sửa có giới hạn (trước và sau khi sửa)
- **Lý do dừng:** `accepted` | **Số vòng:** `2/3` | **Bản tốt nhất:** vòng `2` (điểm `10.0/10`) | **Tokens:** `2773`

| Vòng | Decision | Grounding | Coverage | Risk | Actionability | Tổng điểm | Đạt |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 | `GO` | 5.00 | 3.33 | 1.00 | 7.50 | **4.16** | FAIL |
| 2 | `CONDITIONAL_GO` | 10.00 | 10.00 | 10.00 | 10.00 | **10.00** | PASS |

### Trước khi sửa (vòng 1)
```json
{
  "decision": "GO",
  "summary": "Phát hành ngay vì hiệu năng tốt.",
  "claims": [
    {
      "claim": "148/148 unit test pass.",
      "source_worker": "w-tests",
      "evidence_ref": "TEST-01"
    },
    {
      "claim": "Tải chịu được 5000 RPS không tăng RAM.",
      "source_worker": "w-perf",
      "evidence_ref": "PERF-99"
    }
  ],
  "actions": [
    "Deploy production"
  ]
}
```
**Feedback giám khảo vòng 1:**
- Bỏ/sửa claim không có bằng chứng: evidence_ref 'PERF-99' không tồn tại trong output của w-perf
- Thiếu góc nhìn/bằng chứng từ worker: w-perf, w-security.
- Không được khuyến nghị GO khi còn worker báo severity=high chưa xử lý (cần NO_GO hoặc CONDITIONAL_GO kèm điều kiện vá).
- Nên nêu ít nhất 2 hành động/điều kiện cụ thể.

### Sau khi sửa (vòng 2 — bản được chọn để ship)
```json
{
  "decision": "CONDITIONAL_GO",
  "summary": "Các bài kiểm tra unit/integration test đạt yêu cầu và hiệu năng ổn định, tuy nhiên phát hiện lỗ hổng bảo mật mức high cần vá gấp trước khi release.",
  "claims": [
    {
      "claim": "148/148 unit test và 22/22 integration test đạt trên CI build #912.",
      "source_worker": "w-tests",
      "evidence_ref": "TEST-01"
    },
    {
      "claim": "Thư viện auth-jwt 3.1.0 dính CVE-2026-4412 (mức HIGH, bypass chữ ký khi alg=none).",
      "source_worker": "w-security",
      "evidence_ref": "SEC-02"
    },
    {
      "claim": "p95 latency checkout đạt 180ms ở tải 500 RPS (ngưỡng SLA 250ms).",
      "source_worker": "w-perf",
      "evidence_ref": "PERF-01"
    }
  ],
  "actions": [
    "Vá thư viện auth-jwt lên phiên bản >= 3.2.4 để khắc phục lỗ hổng bảo mật mức HIGH (CVE-2026-4412).",
    "Bật rate limit cho endpoint /api/export trước khi tiến hành release lên production."
  ]
}
```
- **Independent LLM judge:** `{'factual_consistent': True, 'issues': []}`
