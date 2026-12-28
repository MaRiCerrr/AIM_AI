# T03 · MCP permissions: connector chỉ đọc từ chối lệnh xoá

Đề tự soạn, dựa trên phần T03 của [roadmap Tool Calling, MCP](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m3) và yêu cầu nộp T03 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo lộ trình:** quyền do server và host quyết định, không phải do model. **Bài mẫu:** connector chỉ đọc từ chối lệnh xoá.

## Bối cảnh
Server ở [T02](../T02-mcp-server/) chỉ có tool đọc nên chưa cần phân quyền. Giờ server có thêm bình luận và xoá issue, dùng chung cho nhiều ứng dụng. Trợ lý AI chỉ được tra cứu, không được xoá.

## Việc cần làm
Phân quyền cho connector ở cả host và server, rồi cho thấy lệnh xoá trái phép bị từ chối.

## Yêu cầu
1. Chỉ cấp quyền tối thiểu, có luật allow / ask / deny ở host.
2. Server tự kiểm tra quyền của từng tool, kể cả khi host cho phép nhầm.
3. Có log một lần gọi xoá bị từ chối, và dữ liệu vẫn còn nguyên.
4. Token không xuất hiện trong log.
5. Có phân tích rủi ro của connector.

## Expected outcome
Model có đòi xoá thì issue vẫn còn, và nhìn log biết bên nào đã chặn, vì sao.

## Nộp bài
- Link cấu hình quyền, kèm log lần gọi bị từ chối
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
