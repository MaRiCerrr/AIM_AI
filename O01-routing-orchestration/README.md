# O01 — Routing & worker orchestration

Bài thực hành module **M6 · Orchestrator** cho bài mẫu: **phân loại sự cố trên nhiều hệ thống con** (`auth`, `payments`, `database`, `gateway`).

- **Trạng thái:** Đã chạy thật với `gemini-3.5-flash-lite`, chờ push & điền form.
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Log chạy thật:** [log-orchestration.md](log-orchestration.md) | dữ liệu thô: [run-result.json](run-result.json)

## Cấu trúc thư mục
- `subsystems/`: Log & metrics tách biệt của 4 hệ thống (`auth.json`, `payments.json`, `database.json`, `gateway.json`).
- `incidents.json`: 4 sự cố đánh giá (`single_subsystem`, `multi_subsystem`, `ambiguous_cross_subsystem`).
- `router.py`: **Simple Routing baseline** (chọn đúng 1 hệ thống con + 1 worker; có thêm `rule_route` 0 token cho test offline).
- `orchestrator.py`: **Orchestrator-Workers** với giới hạn cứng (`MAX_WORKERS=3`, `MAX_CONCURRENCY=2`, `WORKER_TIMEOUT_S=60s`, `WORKER_MAX_STEPS=3`), cấm tự gọi `orchestrator`, cô lập ngữ cảnh từng worker, graceful degradation và kiểm tra grounding xác định.
- `evaluator.py`: Bộ chấm xác định (recall hệ thống, recall mã event, keyword nguyên nhân gốc, giới hạn cứng, grounding).
- `gemini.py`: Helper gọi Gemini Interactions API (không ghi API key ra log).
- `chay_thu.py`: Runner so sánh thật cả 2 pattern trên 4 sự cố.
- `test_o01.py`: 6 unit test offline.

## Lý giải lựa chọn: Routing vs Orchestrator-Workers (DoD M6 mục 1)
- **Chọn `Simple Routing`** khi sự cố thuộc **đường dẫn đã biết, đơn hệ thống** (`INC-01`, `INC-02`): chỉ mất ~`1.2k` token và `5.6–7.0s`, đạt `100%` độ phủ hệ thống. Dùng orchestrator cho `INC-02` bị **over-orchestration** (`5.18k` token, gấp `4.17x` so với routing nhưng không tăng `keyword_hit_rate`).
- **Chọn `Orchestrator-Workers`** khi sự cố **lan truyền nhiều hệ thống hoặc mơ hồ chưa rõ nguồn gốc** (`INC-03`, `INC-04`): Simple Routing bị kẹt ở triệu chứng biên (`gateway`) và bỏ sót nguyên nhân gốc trong `database`/`payments`. Orchestrator tự tách 3 subtask cô lập, tìm đúng `CREATE INDEX WITHOUT CONCURRENTLY` trên `ledger_entries` (gây khóa SHARE và bão hòa pool `50/50`), trả về kết luận có truy vết bằng chứng đầy đủ (`bad_claims=0`).
- **Đề xuất kiến trúc thực tế (hybrid):** Dùng **router đơn giản làm cửa ngõ mặc định**, chỉ leo thang sang **orchestrator-workers** khi độ tự tin của router thấp hoặc mô tả sự cố có dấu hiệu ảnh hưởng nhiều hệ thống.

## Kết quả chạy thật (`gemini-3.5-flash-lite`)

| Sự cố | Loại | Pattern | Subsystems đã kiểm | Worker | Recall sub | Recall ev | KW hit | Grounding | Tokens | Thời gian (s) | Đạt |
|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| `INC-01` | `single_subsystem` | `routing` | `auth` | 1 | 1.00 | 1.00 | 0.50 | OK | 1215 | 5.64 | PASS |
| `INC-01` | `single_subsystem` | `orchestrator` | `auth` | 1 | 1.00 | 1.00 | 1.00 | OK | 2294 | 15.78 | PASS |
| `INC-02` | `single_subsystem` | `routing` | `payments` | 1 | 1.00 | 0.50 | 0.75 | OK | 1241 | 6.95 | PASS |
| `INC-02` | `single_subsystem` | `orchestrator` | `database, gateway, payments` | 3 | 1.00 | 0.50 | 0.75 | OK | 5181 | 27.89 | PASS |
| `INC-03` | `multi_subsystem` | `routing` | `gateway` | 1 | 0.33 | 0.25 | 0.00 | OK | 1247 | 5.81 | FAIL |
| `INC-03` | `multi_subsystem` | `orchestrator` | `database, gateway, payments` | 3 | 1.00 | 1.00 | 0.80 | OK | 4935 | 55.27 | PASS |
| `INC-04` | `ambiguous_cross_subsystem` | `routing` | `gateway` | 1 | 0.00 | 0.00 | 0.00 | OK | 1222 | 48.98 | FAIL |
| `INC-04` | `ambiguous_cross_subsystem` | `orchestrator` | `auth, database, gateway` | 3 | 0.67 | 0.50 | 0.75 | OK | 5164 | 20.03 | FAIL |

- **Tổng hợp:** Simple Routing đạt **`2/4`** (`4,925` token); Orchestrator-Workers đạt **`3/4`** (`17,574` token, **`3.57x`**).
- **Giới hạn & truy vết:** Cả 4 lượt orchestrator đều giữ `workers <= 3`, `peak_concurrency <= 2`, không tự gọi `orchestrator`, và `grounding_ok=True` (`bad_claims=0`).
- **Hạn chế ghi nhận thật:**
  - Ở `INC-04`, vì giới hạn cứng `MAX_WORKERS=3` (có chủ đích để chặn fan-out) trong khi dữ liệu có 4 hệ thống con cùng có sự kiện trong khung giờ, orchestrator đã chọn `gateway, database, auth` và bỏ qua `payments` (`recall_sub=0.67`, nên bộ chấm nghiêm ngặt vẫn đánh `FAIL` dù đã tìm ra nguyên nhân gốc `DB-01/DB-02/DB-03` với `kw=0.75`).
  - Ở `INC-02`, planner chọn `orchestrate` (3 worker) dù đây là sự cố đơn hệ thống — cho thấy cần siết tiêu chí cổng hybrid trước khi gọi orchestrator để tiết kiệm token.
  - Ở `INC-04` (auth worker), `w3-auth` chỉ trích `AUTH-04` trong `findings` dù `summary` đã nêu đúng lỗi lệch certificate thumbprint (`AUTH-02`).
  - Mỗi worker trong `O01` hiện là **phân tích 1 lượt cô lập (`steps_used=1`)**, không có vòng lặp tool-calling đa bước. `WORKER_MAX_STEPS` chỉ giữ làm tham số trần nếu mở rộng sang worker nhiều bước sau này.

## Cách chạy
```bash
# Test offline (6 ca kiểm tra giới hạn cứng, cô lập ngữ cảnh, graceful degradation, grounding)
python -B -m unittest -v test_o01.py

# Chạy benchmark thật với Gemini (cần GEMINI_API_KEY trong env hoặc ../P01-ac-extraction/.env)
python -B chay_thu.py
```

## Đối chiếu checklist AIM (`O01`)
- **`/roadmap` `c0`** (`Đã thử routing đơn giản trước khi dùng orchestrator`): [router.py](router.py) được chạy làm baseline cho cả 4 sự cố trước [orchestrator.py](orchestrator.py), số liệu đối chiếu đầy đủ ở [log-orchestration.md](log-orchestration.md).
- **`/roadmap` `c1`** (`Số worker có giới hạn cứng`): `MAX_WORKERS=3`, `MAX_CONCURRENCY=2`, `WORKER_TIMEOUT_S=60s`, `WORKER_MAX_STEPS=3`, cấm tự gọi `orchestrator` trong `validate_plan()` — kiểm chứng bằng `test_validate_plan_enforces_hard_cap_and_no_self_spawn` và `test_concurrency_cap_and_context_isolation`.
- **DoD M6 mục 1 (`O01`)** (`Chooses routing vs orchestrator-workers with a written justification`): Đã trình bày rõ ở mục *"Lý giải lựa chọn: Routing vs Orchestrator-Workers"* phía trên, có số liệu thật và chỉ rõ ca `INC-02` bị over-orchestration.
- **M6 Gateway (bonus đã phủ sẵn):** Cô lập ngữ cảnh worker, tổng hợp có truy vết `source_worker + evidence_ref` (`verify_synthesis_grounding`), graceful degradation liệt kê `failed_subtasks` khi worker lỗi (kiểm chứng bằng `test_graceful_degradation_names_failed_subtask`).
