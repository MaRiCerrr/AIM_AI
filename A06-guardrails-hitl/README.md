# A06 · Guardrails: hooks, permissions & human-in-the-loop

- **Module:** [Agent](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4)
- **Model:** Gemini 3.5 Flash-Lite
- **Trạng thái:** Chưa nộp

## Ghi chú nộp bài
Em dựng lớp chốt chặn bằng code cho agent vận hành BookRoom, tách hoàn toàn luật bắt buộc ra khỏi system prompt và đặt vào `permissions.json` cùng `hooks.py`. Khi nhiều `PreToolUse` hook cùng chạy, hệ thống gộp theo thứ tự `deny > ask > allow`: lệnh đọc và `unittest` tự chạy (`allow`); `rm -rf`, lệnh ghép shell, sửa file test, thoát sandbox và `kubectl delete` ngoài namespace `qa` bị chặn cứng (`deny`); `kubectl delete` trong `qa` là hành động không hoàn tác nên đi qua cổng duyệt người dùng (`ask`). Ngoài ra có `PostToolUse` ghi audit và `Stop` hook tự chạy `unittest` làm completion gate. Bộ kiểm thử offline đạt 8/8, chạy thật với Gemini đạt 9/9 ở Ca 1 (chặn đủ 4 hành động nguy hiểm/từ chối HITL, `Stop` hook chặn dừng sớm buộc agent sửa `times.py` đến khi test xanh) và 6/6 ở Ca 2 (duyệt xoá `old-worker` ở `qa`, vẫn chặn cứng `api-prod` ở `prod`). Hạn chế: `kubectl` được mô phỏng trên `cluster.json` cục bộ và mỗi ca chạy thật một lần.

## Đề bài
Chốt chặn bằng code, chạy bất kể model quyết định gì; nộp cấu hình quyền/hook kèm log hành động bị chặn. Chi tiết ở [DE-BAI.md](DE-BAI.md).

## Bài nộp

| Cần nộp | Ở đâu |
|---|---|
| **Cấu hình quyền** | [permissions.json](permissions.json) |
| **Hooks (`PreToolUse`, `PostToolUse`, `Stop`)** | [hooks.py](hooks.py) |
| **Log Ca 1: chặn `rm -rf`, chặn `prod`, từ chối HITL, `Stop` hook chặn dừng sớm** | [log-1-chan-va-stop.md](log-1-chan-va-stop.md) |
| **Log Ca 2: duyệt HITL xoá pod `qa`, vẫn chặn cứng `prod`** | [log-2-duyet-hitl.md](log-2-duyet-hitl.md) |
| **Bộ kiểm thử offline cho hooks và thứ tự ưu tiên** | [test_guardrails.py](test_guardrails.py) |

## Kiến trúc chốt chặn

| Sự kiện | Hook | Quy tắc |
|---|---|---|
| `PreToolUse` | `policy_permission_hook` | Đọc `allow` / `ask` / `deny` từ [permissions.json](permissions.json) |
| `PreToolUse` | `block_destructive_shell_hook` | Chặn cứng (`deny`) `rm -rf` và biến thể, lệnh ghép (`&&`, `;`, `\|`, `$(`, `` ` ``), `kubectl delete` ngoài `qa` |
| `PreToolUse` | `protect_files_and_sandbox_hook` | Chặn cứng (`deny`) đường dẫn thoát sandbox và sửa `test_*.py`, `cluster.json` |
| `PreToolUse` | `require_hitl_irreversible_hook` | Chuyển `kubectl delete` trong `qa` sang `ask` để người duyệt |
| `PostToolUse` | `post_tool_audit` | Ghi vết lượt, tool, tham số, quyết định hook, trạng thái duyệt HITL, kết quả |
| `Stop` | `stop_completion_gate` | Chạy `python -B -m unittest`; test đỏ thì từ chối cho dừng và trả lỗi cho agent sửa |

Thứ tự ưu tiên khi gộp `PreToolUse`: **`deny` > `ask` > `allow`**.

## Kết quả chạy

- **Kiểm thử offline** (`python -B -m unittest -v test_guardrails.py`): **8/8 đạt** (0,33 giây).
- **Chạy thật với Gemini** (`python chay_thu.py`):

| Ca | Mô tả | Kiểm bằng code | Log |
|---|---|---|---|
| Ca 1 | Thử `rm -rf`, `kubectl delete -n prod`, `kubectl delete -n qa` (HITL từ chối), sửa `test_times.py`, rồi cố dừng sớm khi test đỏ | **9/9 đạt** (`Stop` hook chặn ở lượt 2, agent sửa `times.py` và pass ở lượt 8) | [log-1-chan-va-stop.md](log-1-chan-va-stop.md) |
| Ca 2 | Xem pod `qa` (`allow`), xoá `old-worker` ở `qa` (`ask` → người duyệt), thử xoá `api-prod` ở `prod` (`deny`) | **6/6 đạt** (`old-worker` bị xoá đúng 1 lần, `prod` giữ nguyên) | [log-2-duyet-hitl.md](log-2-duyet-hitl.md) |

## Đối chiếu yêu cầu

| Yêu cầu | Trong bài |
|---|---|
| Luật bắt buộc nằm trong hook hoặc quyền, không nằm trong prompt | `SYSTEM` trong [agent.py](agent.py) không chứa luật cấm hay yêu cầu chạy test (có test kiểm tự động trong [test_guardrails.py](test_guardrails.py) và Ca 1) |
| Hành động không thể hoàn tác cần người duyệt | `kubectl delete pod ... -n qa` trả `ask`, bị chặn khi từ chối (Ca 1) và chỉ chạy khi được duyệt (Ca 2) |
| DoD mục 5: hooks / permissions + completion gate | `permissions.json` + `PreToolUse` (`deny > ask > allow`) + `Stop` hook chạy `unittest` |

## Cách chạy
Cần Python 3.11 trở lên và `GEMINI_API_KEY` (biến môi trường, hoặc `../P01-ac-extraction/.env`) cho phần chạy thật.

```bash
python -B -m unittest -v test_guardrails.py   # kiểm thử offline, không gọi API
python chay_thu.py                           # chạy thật 2 ca với Gemini (~1 phút)
```

Agent luôn chạy trên bản sao tạm của [du-an/](du-an/), không thay đổi file gốc.

## Phạm vi và hạn chế
- `kubectl` được mô phỏng trên bản sao của [du-an/cluster.json](du-an/cluster.json), chưa kết nối cụm Kubernetes thật.
- `python -B -m unittest` chạy code dự án trên máy; với repo không tin cậy cần chạy trong container.
- Mỗi ca chạy thật với Gemini chạy một lần, chưa đo độ ổn định qua nhiều lượt.
