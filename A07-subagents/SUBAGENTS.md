# Đặc tả Subagents (A07 · BookRoom Incident Triage)

Tài liệu này mô tả hai subagent dùng trong bài A07. Cấu hình chạy thật được nạp trực tiếp từ frontmatter của từng file Markdown trong [subagents/](subagents/) (theo định dạng subagent của Claude Code).

## Danh sách Subagent

| Tên | File cấu hình | Nhiệm vụ hẹp | Tool được phép | Quyền | Độ sâu tối đa |
|---|---|---|---|---|---|
| `log-investigator` | [subagents/log-investigator.md](subagents/log-investigator.md) | Đọc **một** file log lớn trong `du-lieu/logs/` để tìm nguyên nhân gốc và trả về tóm tắt JSON có trích dẫn số dòng | `search_log`, `read_log_range` | Chỉ đọc `logs/` | 1 (không được giao việc tiếp) |
| `config-auditor` | [subagents/config-auditor.md](subagents/config-auditor.md) | Đọc cấu hình và ghi chú thay đổi trong `du-lieu/repo/` để đối chiếu với dấu hiệu lỗi từ log | `read_doc` | Chỉ đọc `repo/` | 1 (không được giao việc tiếp) |

## Nguyên tắc thiết kế

1. **Cô lập ngữ cảnh (isolated context):** mỗi lần gọi subagent khởi tạo `steps = [brief]` mới hoàn toàn. Lịch sử thô, log dài và các lần gọi tool bên trong subagent **không** được đưa vào ngữ cảnh của agent chính; agent chính chỉ nhận bản tóm tắt JSON ngắn gọn.
2. **Mô tả hẹp & ít tool nhất có thể:**
   - `log-investigator` không truy cập được `repo/`, không có quyền ghi, không có shell, không có tool giao việc tiếp.
   - `config-auditor` không truy cập được `logs/`, không có quyền ghi, không có shell, không có tool giao việc tiếp.
3. **Định dạng output rõ ràng:** cả hai subagent đều bắt buộc trả về JSON đúng schema quy định trong file Markdown của mình; code ở [subagents.py](subagents.py) kiểm tra schema trước khi trả về agent chính.
4. **Chỉ chạy song song các việc độc lập:**
   - Phase 1: điều tra `api-gateway.log` và `booking-worker.log` là **hai việc độc lập** → chạy song song bằng `ThreadPoolExecutor` trên hai ngữ cảnh riêng.
   - Phase 2: đối chiếu `config.yaml` / `CHANGELOG.md` **phụ thuộc** vào dấu hiệu lỗi thu được từ Phase 1 → chạy tuần tự sau khi Phase 1 hoàn tất.
5. **Xác minh kết quả (output verification):**
   - Lớp 1 (code): `verify_schema()` kiểm tra đủ trường và kiểu dữ liệu; `verify_evidence()` đối chiếu từng `{file, line, excerpt}` với file nguồn thật trên đĩa để phát hiện trích dẫn sai/bịa.
   - Lớp 2 (agent chính): agent chính dùng tool `verify_line` kiểm tra lại dòng bằng chứng quan trọng trước khi viết kết luận cuối cùng.

## Contract đầu ra

### `log-investigator`
```json
{
  "log_file": "api-gateway.log",
  "severity": "critical | high | medium | low",
  "error_signature": "chuỗi lỗi ngắn gọn",
  "first_seen": "timestamp xuất hiện đầu tiên",
  "root_cause": "tóm tắt nguyên nhân gốc trong 1-2 câu",
  "evidence": [
    { "line": 612, "excerpt": "trích nguyên văn từ dòng log" }
  ],
  "confidence": "high | medium | low",
  "recommended_check": "việc cần kiểm tra tiếp theo"
}
```

### `config-auditor`
```json
{
  "version": "2.4.1",
  "matches_log_symptom": true,
  "relevant_findings": [
    { "file": "config.yaml", "line": 4, "excerpt": "trích nguyên văn", "note": "ý nghĩa liên quan" }
  ],
  "conclusion": "kết luận đối chiếu ngắn gọn trong 1-2 câu"
}
```
