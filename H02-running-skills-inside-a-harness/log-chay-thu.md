# Log chạy thử vòng đời Skill 3 tầng (H02)

Các kịch bản dùng `SkillHarness` trong `skill_harness.py`; trace đầy đủ nằm tại `trace-skills.jsonl`.

| Kịch bản | Trạng thái | Kết quả lần log (`diagnose_trace`) | Ký tự L1 / L2 / L3 | Ghi chú |
|---|---|---|---|---|
| 1. Đủ 3 tầng (`test-case-design`) | `ok` | `ok` | 259 / 460 / 320 | # Checklist thiết kế test case (Level 3 reference) ; {"ok": true, "count": 3, "missing_groups": []} |
| 2. Harness thiếu `run_script` (case study) | `missing_tool_or_permission` | `missing_tool_or_permission` | 259 / 460 / 0 | Harness thiếu tool/quyền mà skill yêu cầu: ['run_script'] |
| 3. Không tìm thấy (thiếu frontmatter) | `not_discovered` | `not_discovered` | 2 / 0 / 0 | Không kích hoạt skill. |
| 4. Không được chọn (task mơ hồ) | `not_selected` | `not_selected` | 259 / 0 / 0 | Không kích hoạt skill. |
| 5. Lỗi nạp Level 3 (thiếu file phụ) | `load_failed` | `load_failed` | 259 / 460 / 0 | Không tìm thấy file reference: references/missing.md |
| 6. Lỗi thực thi script (`script_failed`) | `script_failed` | `script_failed` | 70 / 93 / 0 | Thiếu trường dữ liệu |
| 7. Trùng tên skill (giữ bản đầu, ghi cảnh báo) | `ok` | `ok` | 54 / 50 / 0 | Đã nạp skill. |
