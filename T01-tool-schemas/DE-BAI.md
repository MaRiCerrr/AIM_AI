# T01 · Tool schemas: Tool tra trạng thái issue

Đề tự soạn, dựa trên phần T01 của [roadmap Tool Calling, MCP](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m3) và yêu cầu nộp T01 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo lộ trình:** model đề xuất tool và tham số, host kiểm tra rồi mới chạy. **Bài mẫu:** tra trạng thái issue.

## Bối cảnh
Team BookRoom hay hỏi một issue đang tới đâu, ai làm, có bị chặn không. Team muốn hỏi model bằng câu thường, nhưng câu trả lời phải lấy từ dữ liệu issue, không được bịa.

## Việc cần làm
Viết tool `get_issue_status` để tra trạng thái theo mã, `search_issues` để tìm khi chưa biết mã, và phần host kiểm tra rồi chạy tool.

## Yêu cầu
1. Tên và mô tả tool rõ ràng, ghi khi nào dùng và khi nào không dùng.
2. Input có kiểu, được validate theo schema trước khi chạy.
3. Lỗi trả về là `is_error` kèm lý do để model sửa được.
4. Có log một lần gọi đúng và một lần trả lỗi.
5. Đo tỉ lệ chọn đúng tool trên bộ câu hỏi có nhãn, đạt từ 90%.
6. Host chặn gọi lặp, thử lại khi API lỗi tạm thời, và không để lộ key trong log.

## Expected outcome
Đọc log là thấy model đề xuất gì, host kiểm tra và trả về gì, và model sửa thế nào khi gặp lỗi.

## Nộp bài
- Link code định nghĩa tool, kèm log một lần gọi đúng và một lần trả lỗi
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
