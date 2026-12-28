# T02 · MCP architecture: MCP server tìm issue

- **Module:** [Tool Calling, MCP](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m3)
- **Thư viện:** [MCP Python SDK](https://pypi.org/project/mcp/) 2.4.1, giao thức MCP 2026-07-28
- **Trạng thái:** Chờ mentor duyệt

## Đề bài
Hiểu vai trò host, client, server và dựng được một MCP server đơn giản. Bài mẫu: server tìm kiếm issue. Cần nộp link repo MCP server, kèm ảnh hoặc video client gọi được server. Chi tiết ở [DE-BAI.md](DE-BAI.md).

## Bài nộp

| File | Nội dung |
|---|---|
| [server.py](server.py) | **MCP server** `bookroom-issues`, chỉ đọc |
| [anh/claude-code-goi-server.png](anh/claude-code-goi-server.png) | **Ảnh** Claude Code gọi được server |
| [.mcp.json](.mcp.json) | Cấu hình để Claude Code kết nối tới server |
| [client.py](client.py) | Client thử server qua stdio và Streamable HTTP |
| [log-client.md](log-client.md) | Kết quả client.py chạy ra, kèm tin nhắn JSON-RPC thật |
| [issues.json](issues.json) | 20 issue giả của dự án BookRoom, giống T01 |

## Host, client, server

| Vai trò | Làm gì | Trong bài |
|---|---|---|
| **Host** | Ứng dụng AI người dùng đang mở. Giữ model, quyết định nối server nào và cho gọi tool nào | Claude Code |
| **Client** | Nằm trong host, mỗi client nối với đúng một server và chuyển tin nhắn JSON-RPC 2.0 | Claude Code tự tạo khi đọc `.mcp.json`. `client.py` là client tự viết để thử |
| **Server** | Đưa ra tools, resources, prompts và chạy khi được gọi. Không biết model nào đang dùng | `server.py` |

Một lượt hỏi đi như sau: host lấy danh sách tool từ server và đưa cho model. Model đề xuất gọi tool, host cho phép, client gửi `tools/call` tới server. Server kiểm tra tham số, chạy, rồi trả kết quả hoặc `isError` kèm lý do.

## Tools, resources, prompts

| Loại | Ai quyết định dùng | Trong server |
|---|---|---|
| **Tools:** hành động để gọi | Model | `search_issues` tìm issue, `get_issue_status` tra một issue |
| **Resources:** dữ liệu có địa chỉ để đọc | Ứng dụng hoặc người dùng | `issue://list` là danh sách, `issue://{issue_key}` là một issue |
| **Prompts:** mẫu câu hỏi viết sẵn | Người dùng | `bao_cao_issue_bi_chan` lập báo cáo issue bị chặn |

## stdio và Streamable HTTP

| | stdio | Streamable HTTP |
|---|---|---|
| Cách chạy | Client tự bật server trên cùng máy, trao đổi qua stdin và stdout | Server chạy sẵn ở một địa chỉ, client gửi HTTP POST tới |
| Dùng khi | Server chỉ phục vụ một người, cần file hoặc công cụ trên máy người đó | Nhiều người hoặc nhiều ứng dụng dùng chung, server nằm ở máy khác |
| Cần lưu ý | Không in gì khác ra stdout, vì sẽ lẫn vào tin nhắn | Cần HTTPS và đăng nhập khi mở ra ngoài máy |
| Trong bài | `python server.py` | `python server.py --http`, chỉ mở trong máy |

Hai cách chỉ khác đường truyền. `client.py` gọi cùng một bộ lời gọi qua cả hai và nhận kết quả giống hệt nhau.

## Kết quả
![Claude Code gọi server bookroom-issues](anh/claude-code-goi-server.png)

| Thử bằng | Kết quả |
|---|---|
| **Claude Code**, hỏi các issue đang bị chặn | Model gọi `search_issues` ra 3 issue, rồi gọi `get_issue_status` cho từng cái và trả lời đúng người phụ trách, issue đang chặn |
| **Claude Code**, hỏi BR-198 | Server báo lỗi issue đã gộp vào BR-204. Model tự tra tiếp BR-204 và báo mã đã đổi |
| **client.py** | Gọi được cả tools, resources, prompts. stdio và Streamable HTTP cho kết quả giống hệt nhau |

Claude Code chạy với model Claude Haiku 5.5. Mỗi câu thử một lần khi chỉ bật hai tool của server. Câu đầu chạy thêm một lần để chụp ảnh, lần này không tắt các tool có sẵn của Claude Code.

## Đối chiếu yêu cầu

| Nguồn | Yêu cầu | Trong bài |
|---|---|---|
| Lộ trình, DoD | Dựng và cấu hình được MCP server | `server.py` và `.mcp.json` |
| Lộ trình | Ảnh client gọi được server | Mục Kết quả |
| Lộ trình, DoD | Phân biệt tools, resources, prompts | Server có đủ cả ba, bảng ở trên |
| Lộ trình, DoD | Khi nào dùng stdio, khi nào dùng Streamable HTTP | Chạy được cả hai, bảng ở trên |
| DoD | Giải thích host, client, server | Bảng ở trên |
| Roadmap | Tin nhắn JSON-RPC 2.0, thương lượng khả năng lúc kết nối | Mục 3 trong `log-client.md`: `initialize`, `tools/list`, `tools/call` |
| Roadmap | Ghi rõ contract của tool | Mô tả và kiểu tham số nằm trong `tools/list`. Lỗi trả về khi gọi tool, xem mục 1 trong log |
| Roadmap | Tách riêng phần phân quyền | Server chỉ có tool đọc. Quyền do host quyết định, làm kỹ ở T03 |
| Evaluation gateway | Chặn tool lạ và tham số sai | Server trả `isError` kèm lý do, xem mục 1 trong log |

**Về phiên bản giao thức:** roadmap ghi khả năng được thương lượng lúc khởi tạo bằng `initialize`. Bản MCP 2026-07-28 đã bỏ bước này: client có thể hỏi `server/discover`, và mỗi tin nhắn tự ghi phiên bản. Server trong bài nhận được cả hai kiểu, log có đủ.

**Phía client** cũng có ba khả năng: sampling (server nhờ client gọi model), roots (client báo thư mục được làm việc) và elicitation (server hỏi thêm người dùng). Bài không dùng vì server chỉ tra cứu. Bản 2026-07-28 cũng khuyên không dùng sampling và roots cho server mới.

## Cách chạy
Cần Python 3.11 trở lên. Trên Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python client.py      # thử server, ghi log-client.md
claude --mcp-config .mcp.json --strict-mcp-config   # mở Claude Code, chỉ nối server này
```

Nhớ bật `.venv` trước khi mở Claude Code, vì `.mcp.json` gọi `python`. Dùng nhầm Python chưa cài `mcp` thì server không lên.

## Hạn chế
- Bản HTTP chưa có đăng nhập nên chỉ mở trong máy. Phần phân quyền làm ở T03.
- Dữ liệu là file JSON giả, chưa nối với Jira hay GitHub thật.
