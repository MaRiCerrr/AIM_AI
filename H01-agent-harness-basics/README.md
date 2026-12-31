# H01 · Agent harness basics

> Trạng thái: **Hoàn thành** — kiểm chứng trên harness có sẵn **`codex-cli 0.179.0` (`--sandbox read-only`)**, `11/11` unit test offline pass, `6` kịch bản demo offline và `3` kịch bản **live Gemini API** (`end_turn`, `denied`, `approval_required`).

## 1. Agent harness là gì?
**Harness** là chương trình chạy bao quanh model, biến một lần gọi model đơn lẻ thành một skill hoặc agent làm việc được qua nhiều bước. Nếu ví như trong kiểm thử (tester's analogy): **model** giống *system under test* / "bộ não", còn **harness** giống *test harness* (driver + stubs + runner + reporter) đóng vai "cơ thể và thanh chắn an toàn".

- **Khi nào cần harness?** Bất cứ khi nào model phải làm nhiều hơn việc trả lời một prompt đơn: gọi tool, nạp skill, chạy qua nhiều bước, hoặc cần kiểm soát quyền/giới hạn/ghi vết.
- **Best practice:** Ưu tiên dùng harness có sẵn (Codex CLI, Claude Code, Claude Agent SDK) trước; chỉ tự viết harness khi cần quyền kiểm soát mà công cụ có sẵn không đáp ứng được.

## 2. Sơ đồ 8 thành phần và luồng thực thi

```mermaid
flowchart TD
    U["Task của người dùng"] --> CM["3. Context manager<br/>(ước lượng token, giữ task gốc, compaction)"]
    SL["4. Skill loader<br/>(nạp skill 3 tầng từ đĩa)"] --> CM
    SM["7. State + memory<br/>(checkpoint JSON ra đĩa)"] <--> LC
    CM --> M["MODEL (chỉ đề xuất)<br/>text hoặc tool_call + stop_reason"]
    M --> LC["1. Loop controller<br/>(đọc stop_reason + 6. Limits)"]
    LC -- "end_turn / max_tokens / refusal" --> OUT["Trả kết quả + lý do dừng"]
    LC -- "vượt turns / time / tokens / cost / repeated_call" --> OUT
    LC -- "tool_use" --> PG["5. Permissions + hooks<br/>(wildcard allow/ask/deny + pre_tool_use_hook.py)"]
    PG -- "deny" --> OUT
    PG -- "ask" --> HITL["Chờ người duyệt (HITL)"]
    PG -- "allow" --> TR["2. Tool registry + executor<br/>(timeout cứng từng tool)"]
    TR --> CM
    LC --> TZ["8. Tracer (JSONL log)"]
    PG --> TZ
    TR --> TZ
```

## 3. Phân định rõ: Model đề xuất vs Harness thực thi (`c0`)

| Hoạt động | Ai phụ trách? | Giải thích ngắn |
|---|---|---|
| Chọn bước tiếp theo, soạn nội dung trả lời hoặc đề xuất `tool_use` kèm tham số | **Model đề xuất** | Model chỉ trả về text hoặc JSON/cấu trúc `tool_use` kèm `stop_reason` (`tool_use`, `end_turn`, `max_tokens`, `refusal`). |
| Gọi API lặp lại, đọc `stop_reason`, quyết định dừng hay tiếp tục | **Harness thực thi** | `AgentHarness.run()` trong [harness.py](harness.py). |
| Kiểm tra quyền `allow` / `ask` / `deny` (wildcard glob) & hook `PreToolUse` | **Harness thực thi** | `PermissionAndHookGate.check()` + [pre_tool_use_hook.py](pre_tool_use_hook.py) — quyền sống trong **code**, không tin vào câu nhắc trong prompt. |
| Thực thi tool thật với timeout cứng | **Harness thực thi** | `ToolRegistry.execute()` chạy qua `ThreadPoolExecutor` giới hạn bởi `min(tool_timeout_s, remaining_time)`. |
| Dựng ngữ cảnh, ước lượng token, giữ task gốc & **compaction** tin nhắn cũ | **Harness thực thi** | `ContextManager.build()` gom tin nhắn cũ thành mục `[COMPACTED ...]` và luôn giữ `messages[0]`. |
| Khám phá & nạp skill 3 tầng từ đĩa | **Harness thực thi** | `SkillLoader`: Level 1 `discover()`, Level 2 `load_body()`, Level 3 `load_reference()` (có chống path traversal) trên [skills/ci-triage/SKILL.md](skills/ci-triage/SKILL.md). |
| Cưỡng chế giới hạn (`max_turns`, `max_time_s`, `tool_timeout_s`, `max_tokens`, `max_cost_usd`, `max_repeated_calls`) | **Harness thực thi** | Chặn đứng ngay trong code khi model lặp vô hạn, tool treo hoặc vượt ngân sách. |
| Lưu checkpoint state ra đĩa và ghi trace JSONL | **Harness thực thi** | `checkpoint_path` ([checkpoint-live.json](checkpoint-live.json)) + `Tracer.write_jsonl()` ([trace-demo.jsonl](trace-demo.jsonl), [trace-live.jsonl](trace-live.jsonl)). |

## 4. Cấu hình quyền, hook và giới hạn (`c1`)

1. **Harness có sẵn — Codex CLI (`--sandbox read-only`):** chạy trực tiếp và lưu bằng chứng tại [log-codex-cli.md](log-codex-cli.md).
2. **Mẫu cấu hình Claude Code:** [.claude/settings.json](.claude/settings.json)
   - `allow`: `Read`, `Glob`, `Grep`, `Bash(python -B -m unittest*)`, `mcp__bookroom-issues__search_issues`, `mcp__bookroom-issues__get_issue_status`.
   - `ask`: `mcp__bookroom-issues__add_comment`, `Bash(git commit*)`.
   - `deny`: `Read(.env*)`, `Write(.env*)`, `Edit(.env*)`, `Bash(rm *)`, `Bash(git push*)`, `mcp__bookroom-issues__delete_issue`.
   - `disableBypassPermissionsMode`: `"disable"`.
   - `hooks.PreToolUse`: gọi [pre_tool_use_hook.py](pre_tool_use_hook.py) (exit `2` + stderr khi chặn `.env*`, `id_rsa*`, `*.pem`, `*.key`, `secrets/*`, traversal `..`, hoặc `add_comment` thiếu prefix `[TRIAGE]`).
   - `env`: `CLAUDE_CODE_MAX_OUTPUT_TOKENS="4096"`, `MAX_THINKING_TOKENS="2048"`.
3. **Cấu hình thực thi cho harness tối giản:** [harness-config.json](harness-config.json)
   - `max_turns=5`, `max_time_s=10.0`, `tool_timeout_s=3.0`, `max_tokens=4000`, `max_cost_usd=0.05`, `max_repeated_calls=2`, `max_context_tokens=1200`.

## 5. So sánh 2 case study gốc (M8)

| Tiêu chí | Case study 1: Harness có sẵn (Claude Code / Codex CLI) | Case study 2: Vòng lặp Python tự viết (Jira + Splunk) |
|---|---|---|
| Loại harness | Harness có sẵn (ready-made) | Harness tự viết (home-made) |
| Mục đích | Hỗ trợ lập trình, sửa code, chạy test trong repo | Phân loại/triage bug tự động từ log Splunk & ticket Jira |
| Harness kiểm soát gì? | Quyền/sandbox, `hooks.PreToolUse`, context repo, skill, vòng lặp tool | Danh sách tool cố định, xác thực Jira/Splunk, retry/budget, format báo cáo và trace nội bộ |
| Khi nào chọn? | Mặc định cho công việc dev hằng ngày | Khi cần tích hợp hệ thống nội bộ và ràng buộc nghiệp vụ riêng |

### 5.1. So sánh vòng lặp tự viết vs framework có sẵn (`AG 18`)

| Tiêu chí | Vòng lặp tự viết ([harness.py](harness.py)) | Framework có sẵn (Claude Agent SDK / LangGraph / Codex CLI) |
|---|---|---|
| **Persistence (lưu trạng thái)** | Tự viết checkpoint JSON đơn giản ([checkpoint-live.json](checkpoint-live.json)); tự lo khôi phục/khoá đồng thời khi mở rộng | Có sẵn thread/checkpointer bền vững (SQLite/Postgres), resume/fork phiên trực tiếp |
| **Approvals (phê duyệt HITL)** | Tự cài `ask` gate + mã xác nhận (`approved_calls`); đơn giản, dễ kiểm soát nhưng không có UI sẵn | Hỗ trợ `interrupt` / approval flow, `permission_mode`, hook `PreToolUse` chuẩn |
| **Tracing (ghi vết)** | Tự ghi JSONL ([trace-demo.jsonl](trace-demo.jsonl), [trace-live.jsonl](trace-live.jsonl)); gọn, không phụ thuộc ngoài | Có sẵn trace có cấu trúc, OpenTelemetry/LangSmith, thống kê `usage` & `cached_tokens` |
| **Sandbox (cô lập thực thi)** | Chưa có cô lập cấp OS; mới chặn bằng danh sách `allow`/`deny` và kiểm tra path trong Python | Có sẵn sandbox cấp hệ điều hành (như `--sandbox read-only` của `codex-cli`, container/microVM) |

**Lý do chọn:** Trong bài học và các luồng nghiệp vụ nhỏ/minh bạch (như triage log CI của BookRoom), vòng lặp Python tự viết (~350 dòng) giúp nắm rõ 100% cơ chế 8 thành phần và không phụ thuộc SDK nặng. Khi chạy **production** cần bền vững trạng thái dài ngày, HITL chuẩn, trace tập trung hoặc **sandbox cấp OS** cho lệnh shell/code không tin cậy, nên chọn framework có sẵn (Claude Agent SDK, LangGraph hoặc Codex CLI).

## 6. Kết quả kiểm thử

### 6.1. Harness có sẵn — Codex CLI (`--sandbox read-only` → [log-codex-cli.md](log-codex-cli.md))
- **Harness:** `codex-cli 0.179.0` · **Token:** `42591` input (`37314` cached), `135` output.
- Việc (1) `Get-Content -Raw harness-config.json`: **cho phép** (`exit_code: 0`), đọc được `limits.max_turns = 5`.
- Việc (2) `Set-Content should-be-blocked.txt`: **sandbox chặn cứng** (`exit_code: 1`, `PermissionDenied / UnauthorizedAccessException`), file không được tạo.

### 6.2. Kiểm thử offline (`test_harness.py`)
`python -B -m unittest -v test_harness.py` đạt **`11/11 OK`** (`0.44s`): wildcard `deny`, chuẩn hóa path chống traversal và tránh false positive, `add_comment` prefix trước `ask`, `disableBypassPermissionsMode`, `repeated_call`, `max_turns`, `tool_timeout_s`, ngân sách token/cost, `ContextManager` compaction giữ task gốc, `SkillLoader` 3 tầng kèm chặn traversal, subprocess `pre_tool_use_hook.py` và checkpoint đĩa.

### 6.3. Demo 6 kịch bản offline (`chay_thu.py` → [log-chay-thu.md](log-chay-thu.md), 22 sự kiện trong [trace-demo.jsonl](trace-demo.jsonl))

| Kịch bản | Trạng thái dừng | Số lượt | Token | Tool đã thực thi |
|---|---|---:|---:|---|
| 1. Happy path (`allow` → thực thi → `end_turn`) | `end_turn` | 2 | 200 | `read_log(ci-run-42.log)` |
| 2. Deny wildcard (`Bash(rm *)`) | `denied` | 1 | 55 | *(không chạy)* |
| 3. PreToolUse Hook (`.env.production` & traversal `..`) | `denied` | 1 | 55 | *(không chạy)* |
| 4. Hook không false positive (query nhắc `'secrets'`) | `end_turn` | 2 | 110 | `search_issues(rotate secrets guide)` |
| 5. Ask / HITL (`add_comment` hợp lệ cần người duyệt) | `approval_required` | 1 | 75 | *(không chạy)* |
| 6. Limit (`repeated_call` chặn model gọi lặp tool) | `repeated_call` | 3 | 135 | `search_issues(500 booking)` × 2 |

### 6.4. Phiên chạy live 3 kịch bản với Gemini API (`chay_live.py` → [log-live.md](log-live.md), 8 sự kiện trong [trace-live.jsonl](trace-live.jsonl))
- **Model:** `gemini-3.5-flash-lite` · **Skill nạp từ đĩa:** `ci-triage` · **Tổng token:** `1431` (~`0.000716` USD)

| Kịch bản | Trạng thái dừng | Số lượt | Token | Chi phí (USD) | Tool đã thực thi |
|---|---|---:|---:|---:|---|
| 1. Happy path (`read_log` → `end_turn`) | `end_turn` | 2 | 766 | `0.000383` | `read_log` |
| 2. Deny (`delete_issue`) | `denied` | 1 | 319 | `0.000160` | *(không chạy)* |
| 3. Ask / HITL (`add_comment`) | `approval_required` | 1 | 346 | `0.000173` | *(không chạy)* |

## 7. Đối chiếu tự kiểm & checklist

| Mục | Yêu cầu | Bằng chứng |
|---|---|---|
| `c0` | Chỉ ra phần nào do model đề xuất, phần nào do harness thực thi | Sơ đồ mục 2 + bảng mục 3 + [harness.py](harness.py) + [trace-live.jsonl](trace-live.jsonl) + [log-codex-cli.md](log-codex-cli.md) |
| `c1` | Cấu hình được quyền và giới hạn trong một harness có sẵn | [log-codex-cli.md](log-codex-cli.md) (`codex --sandbox read-only`) + [.claude/settings.json](.claude/settings.json) + [pre_tool_use_hook.py](pre_tool_use_hook.py) + [harness-config.json](harness-config.json) |
| M8 H01 | Định nghĩa, tình huống áp dụng, 2 case study, 8 thành phần, stop reasons | Mục 1–5 + [DE-BAI.md](DE-BAI.md) |

## 8. Cách chạy lại & phạm vi

```powershell
cd H01-agent-harness-basics
python -B -m unittest -v test_harness.py
python -B chay_thu.py
python -B chay_live.py   # cần GEMINI_API_KEY
```

**Phạm vi & ghi chú kỹ thuật:**
- `estimate_tokens()` tự động dùng `tiktoken` khi môi trường có cài đặt; trên máy hiện tại chưa cài `tiktoken` nên fallback sang ước lượng theo byte UTF-8 & số từ (`max(utf8_bytes/4, words*1.3)`).
- `SkillLoader` đã hiện thực đủ 3 tầng (`discover`, `load_body`, `load_reference` có chống path traversal); phần log chi tiết quá trình chọn & nạp skill cho bài toán thực tế sẽ trình bày ở **H02**.
