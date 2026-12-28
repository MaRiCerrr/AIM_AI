# T02 · MCP architecture: MCP server tìm issue

Đề tự soạn, dựa trên phần T02 của [roadmap Tool Calling, MCP](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m3) và yêu cầu nộp T02 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo lộ trình:** hiểu vai trò host, client, server và dựng được một MCP server đơn giản. **Bài mẫu:** server tìm kiếm issue.

## Bối cảnh
Ở [T01](../T01-tool-schemas/), hai tool tra issue BookRoom nằm chung với script gọi model, nên ứng dụng khác muốn dùng thì phải chép code. Team muốn viết một lần, rồi ứng dụng AI nào hỗ trợ MCP cũng dùng được.

## Việc cần làm
Đưa hai tool đó vào một MCP server, và cho một client thật gọi được.

## Yêu cầu
1. Server có đủ tools, resources và prompts, giải thích được khác nhau chỗ nào.
2. Chạy được qua stdio và Streamable HTTP, giải thích được khi nào dùng cách nào.
3. Có cấu hình để ứng dụng AI kết nối tới server.
4. Có tin nhắn thật từ lúc kết nối, liệt kê tool tới lúc gọi tool.
5. Có ảnh ứng dụng AI gọi được server.

## Expected outcome
Mở repo là chạy được server, và nhìn log thấy host, client, server mỗi bên làm gì.

## Nộp bài
- Link repo MCP server, kèm ảnh client gọi được server
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
