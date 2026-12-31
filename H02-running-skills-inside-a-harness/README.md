# H02 · Running skills inside a harness

> Trạng thái: **Hoàn thành** — `7/7` unit test offline pass, `7` kịch bản lần log offline (`33` sự kiện) và `3` kịch bản **live Gemini API** (`test-case-design`, `bug-triage`, `not_selected`) đều đạt đúng kỳ vọng.

## 1. Skill "sống dậy" bên trong harness như thế nào?
Một **skill** chỉ là các file thụ động (`SKILL.md`, tài liệu tham khảo, script). **Harness** là bên biến chúng thành năng lực thực sự: quét thư mục lúc khởi động, hiển thị mô tả ngắn cho model, nạp hướng dẫn khi được chọn và cung cấp tool để đọc file/chạy script trong phạm vi quyền cho phép.

- **Nguyên tắc cốt lõi:** Skill **không bao giờ** làm được nhiều hơn những gì tool và quyền của harness cho phép.
- **Khi nào nên đóng gói thành skill chạy trong harness?** Khi quy trình của team lặp lại nhiều lần (triage bug, thiết kế test case, viết release note), cần tái sử dụng cho nhiều agent và muốn tách hướng dẫn/script khỏi prompt hệ thống để chỉ nạp khi cần.

## 2. Ba mức nạp skill (`c0`)

```mermaid
flowchart LR
    S["Khởi động harness"] --> L1["Level 1: Metadata<br/>(name + description — luôn nạp)"]
    L1 --> M{"Model có chọn skill?"}
    M -- "Không" --> NS["Dừng: not_selected"]
    M -- "Có" --> L2["Level 2: SKILL.md<br/>(nạp khi kích hoạt)"]
    L2 --> P{"Harness đủ required_tools?"}
    P -- "Thiếu" --> MP["Dừng: missing_tool_or_permission"]
    P -- "Đủ" --> L3["Level 3: references/* & scripts/*<br/>(chỉ đọc/chạy khi cần)"]
    L3 --> OK["Hoàn tất + ghi trace JSONL"]
```

| Mức nạp | Nạp gì? | Khi nào nạp? | Kích thước thực tế (`test-case-design`) |
|---|---|---|---:|
| **Level 1** | Frontmatter `name` + `description` | Luôn có trong ngữ cảnh khi khởi động harness | `259` ký tự (gồm cả 2 skill) |
| **Level 2** | Toàn văn `SKILL.md` | Chỉ khi task khớp và model chọn skill | `460` ký tự |
| **Level 3** | `references/checklist.md` & output `scripts/validate_cases.py` | Chỉ khi bước thực hiện thực sự cần | `320` ký tự |

## 3. Cách lần lỗi trong log khi skill chạy sai (`c1`)

Hàm `diagnose_trace(events, expected_skill)` trong [skill_harness.py](skill_harness.py) kiểm tra theo đúng 5 mắt xích:

| Thứ tự | Sự kiện cần kiểm tra | Nếu thiếu / lỗi | Nguyên nhân điển hình |
|---:|---|---|---|
| 1 | `skill_discovered` (`ok: true`) | `not_discovered` | Đặt sai thư mục, thiếu frontmatter, hoặc **trùng tên skill** (`name` collision) |
| 2 | `skill_selected` | `not_selected` | `description` mơ hồ hoặc task không khớp nên model không chọn |
| 3 | `skill_loaded` / `skill_reference_loaded` (`ok: true`) | `load_failed` | File phụ không tồn tại hoặc đường dẫn vượt ngoài thư mục skill |
| 4 | `skill_permission_check` (`ok: true`) | `missing_tool_or_permission` | Harness thiếu tool/quyền mà skill yêu cầu (ví dụ thiếu `run_script`) |
| 5 | `skill_script_executed` (`ok: true`) | `script_failed` | Script phụ thoát mã lỗi hoặc gặp ngoại lệ |

## 4. Case study gốc (M8 / H02)
Skill `test-case-design` khai báo `required_tools: read_file, run_script`:
- Chạy trên harness **đủ quyền** (`{"read_file", "run_script"}`, giống Claude Code): đọc `references/checklist.md` và chạy `scripts/validate_cases.py` thành công (`ok: true`).
- Chạy trên harness **thiếu shell/script tool** (`{"read_file"}`): bị chặn đúng ở bước `skill_permission_check` (`missing_tool_or_permission`).

## 5. Kết quả kiểm thử

### 5.1. Unit test offline (`test_skill_harness.py`)
`python -B -m unittest -v test_skill_harness.py` đạt **`7/7 OK`** (`0.28s`), phủ đủ 3 mức nạp, thiếu `run_script`, thiếu frontmatter, không được chọn, thiếu/traversal reference, `script_failed` và cảnh báo trùng tên skill.

### 5.2. Demo 7 kịch bản offline (`chay_thu.py` → [log-chay-thu.md](log-chay-thu.md), 33 sự kiện trong [trace-skills.jsonl](trace-skills.jsonl))

| Kịch bản | Trạng thái | Kết quả lần log | Ký tự L1 / L2 / L3 |
|---|---|---|---|
| 1. Đủ 3 tầng (`test-case-design`) | `ok` | `ok` | `259 / 460 / 320` |
| 2. Harness thiếu `run_script` (case study) | `missing_tool_or_permission` | `missing_tool_or_permission` | `259 / 460 / 0` |
| 3. Không tìm thấy (thiếu frontmatter) | `not_discovered` | `not_discovered` | `2 / 0 / 0` |
| 4. Không được chọn (task mơ hồ) | `not_selected` | `not_selected` | `259 / 0 / 0` |
| 5. Lỗi nạp Level 3 (thiếu file phụ) | `load_failed` | `load_failed` | `259 / 460 / 0` |
| 6. Lỗi thực thi script (`script_failed`) | `script_failed` | `script_failed` | `70 / 93 / 0` |
| 7. Trùng tên skill (giữ bản đầu, ghi cảnh báo) | `ok` | `ok` | `54 / 50 / 0` |

### 5.3. Phiên chạy live 3 kịch bản với Gemini API (`chay_live.py` → [log-live.md](log-live.md), 16 sự kiện trong [trace-live.jsonl](trace-live.jsonl))
- **Model:** `gemini-3.5-flash-lite` · **Tổng token:** `747` (~`0.000373` USD)

| Kịch bản | Skill được chọn | Trạng thái | `diagnose_trace` | Ký tự L1 / L2 / L3 |
|---|---|---|---|---|
| 1. Thiết kế test case (model tự sinh 3 JSON → validate) | `test-case-design` | `ok` | `ok` | `259 / 460 / 320` |
| 2. Phân loại bug (`bug-triage`) | `bug-triage` | `ok` | `ok` | `259 / 345 / 229` |
| 3. Task ngoài phạm vi (kỳ vọng `not_selected`) | `None` | `not_selected` | `not_selected` | `259 / 0 / 0` |

## 6. Đối chiếu tự kiểm & checklist

| Mục | Yêu cầu | Bằng chứng |
|---|---|---|
| Cần nộp | Log cho thấy skill được tìm thấy, chọn và nạp | [trace-live.jsonl](trace-live.jsonl), [log-live.md](log-live.md), [trace-skills.jsonl](trace-skills.jsonl), [log-chay-thu.md](log-chay-thu.md) |
| `c0` | Giải thích được 3 mức nạp của skill | Mục 2 + số ký tự L1/L2/L3 thực tế |
| `c1` | Lần được trong log khi skill chạy sai | Hàm `diagnose_trace()` trong [skill_harness.py](skill_harness.py) + bảng mục 3 & 5.2 |
| M8 H02 | Định nghĩa, case study, best practice tương thích quyền | Mục 1 & 4 + [DE-BAI.md](DE-BAI.md) |

## 7. Cách chạy lại

```powershell
cd H02-running-skills-inside-a-harness
python -B -m unittest -v test_skill_harness.py
python -B chay_thu.py
python -B chay_live.py   # cần GEMINI_API_KEY
```
