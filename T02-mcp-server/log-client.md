# Log client gọi server

Chạy lúc 2026-12-28 11:49:03. File này do client.py ghi.

## 1. Qua stdio

Server `bookroom-issues` 1.0.0, giao thức 2026-07-28.

| Loại | Server có |
|---|---|
| Tools | `search_issues`, `get_issue_status` |
| Resources | `issue://list`, `issue://{issue_key}` |
| Prompts | `bao_cao_issue_bi_chan` |

| Gọi | is_error | Kết quả |
|---|---|---|
| `search_issues {"status": "blocked"}` | false | {"total":3,"issues":[{"key":"BR-203","title":"Nhắc lịch họp qua email","status":"blocked"},{"key":"BR-211","title":"Đồng bộ với Google Calendar","status":"blocked"},{"key":"BR-212","title":"Gợi ý phòng trống gần nhất","status":"blocked"}]} |
| `get_issue_status {"issue_key": "BR-203"}` | false | {"key":"BR-203","title":"Nhắc lịch họp qua email","status":"blocked","assignee":"Hoa","updated_at":"2026-12-23","blocked_by":"BR-202"} |
| `get_issue_status {"issue_key": "BR-198"}` | true | Error executing tool get_issue_status: BR-198 đã được gộp vào BR-204. Gọi tiếp get_issue_status với issue_key BR-204, rồi báo người dùng mã đã đổi. |
| `get_issue_status {"issue_key": "203"}` | true | Error executing tool get_issue_status: issue_key "203" sai định dạng. Mã issue gồm BR- và số thứ tự, ví dụ BR-203. |
| `delete_issue {"issue_key": "BR-203"}` | true | Unknown tool: delete_issue |
| đọc resource `issue://BR-203` | | {"key": "BR-203", "title": "Nhắc lịch họp qua email", "status": "blocked", "assignee": "Hoa", "updated_at": "2026-12-23", "blocked_by": "BR-202"} |
| đọc resource `issue://BR-999` | | Lỗi JSON-RPC: Không có issue BR-999 |
| lấy prompt `bao_cao_issue_bi_chan` | | Tìm các issue BookRoom đang bị chặn. Với mỗi issue, tra xem ai phụ trách, bị issue nào chặn và issue chặn đó đang tới đâu. Trình bày thành bảng, cuối cùng nêu việc cần gỡ trước. |

## 2. Qua Streamable HTTP

Server chạy ở http://127.0.0.1:8000/mcp.

Cùng các lời gọi trên, kết quả giống hệt qua stdio.

## 3. Tin nhắn JSON-RPC qua stdio

### Bản 2025-11-25: bắt tay bằng initialize rồi mới gọi

**Client gửi `initialize`:**

```json
{
  "jsonrpc": "2.0",
  "method": "initialize",
  "id": 1,
  "params": {
    "protocolVersion": "2025-11-25",
    "capabilities": {},
    "clientInfo": {
      "name": "client.py",
      "version": "1.0.0"
    }
  }
}
```

**Server trả:**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "capabilities": {
      "prompts": {
        "listChanged": false
      },
      "resources": {
        "listChanged": false,
        "subscribe": false
      },
      "tools": {
        "listChanged": false
      }
    },
    "instructions": "Tra cứu issue của dự án BookRoom. Chỉ đọc, không tạo hay sửa issue.",
    "protocolVersion": "2025-11-25",
    "serverInfo": {
      "name": "bookroom-issues",
      "version": "1.0.0"
    }
  }
}
```

**Client gửi `notifications/initialized`:**

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

**Client gửi `tools/list`:**

```json
{
  "jsonrpc": "2.0",
  "method": "tools/list",
  "id": 3,
  "params": {}
}
```

**Server trả:**

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "tools": [
      {
        "annotations": {
          "openWorldHint": false,
          "readOnlyHint": true
        },
        "description": "Tìm issue trong dự án BookRoom theo tên hoặc trạng thái.\n\n    Dùng khi chưa có mã issue, hoặc muốn xem danh sách. Đã có mã thì dùng get_issue_status.\n    Cần ít nhất một trong hai tham số. Trả về total và tối đa 5 issue (key, title, status).\n    total lớn hơn số issue trả về thì báo người dùng tổng số và nói danh sách chưa đủ.",
        "inputSchema": {
          "properties": {
            "keyword": {
              "default": "",
              "description": "Từ khóa tiếng Việt có trong tên issue, ví dụ: đặt phòng.",
              "type": "string"
            },
            "status": {
              "anyOf": [
                {
                  "enum": [
                    "todo",
                    "in_progress",
                    "blocked",
                    "done"
                  ],
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "default": null,
              "description": "Trạng thái cần lọc."
            }
          },
          "type": "object"
        },
        "name": "search_issues"
      },
      {
        "annotations": {
          "openWorldHint": false,
          "readOnlyHint": true
        },
        "description": "Tra trạng thái hiện tại của một issue trong dự án BookRoom.\n\n    Dùng khi đã có mã issue. Chưa biết mã thì dùng search_issues. Hỏi nhiều issue thì gọi nhiều lần.\n    Trả về key, title, status (todo: chưa làm, in_progress: đang làm, blocked: bị chặn, done: đã xong),\n    assignee (người phụ trách, null nếu chưa giao), updated_at (ngày cập nhật cuối, không phải ngày hoàn thành)\n    và blocked_by (mã issue đang chặn, hoặc null).",
        "inputSchema": {
          "properties": {
            "issue_key": {
              "description": "Mã issue, gồm BR- và số thứ tự. Chép đúng số người dùng viết, kể cả số 0 ở đầu, không tự sửa.",
              "pattern": "^BR-[0-9]+$",
              "type": "string"
            }
          },
          "required": [
            "issue_key"
          ],
          "type": "object"
        },
        "name": "get_issue_status"
      }
    ]
  }
}
```

**Client gửi `tools/call`:**

```json
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "id": 4,
  "params": {
    "name": "get_issue_status",
    "arguments": {
      "issue_key": "BR-203"
    }
  }
}
```

**Server trả:**

```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "result": {
    "content": [
      {
        "text": "{\"key\":\"BR-203\",\"title\":\"Nhắc lịch họp qua email\",\"status\":\"blocked\",\"assignee\":\"Hoa\",\"updated_at\":\"2026-12-23\",\"blocked_by\":\"BR-202\"}",
        "type": "text"
      }
    ],
    "isError": false
  }
}
```

### Bản 2026-07-28: không bắt tay, mỗi tin nhắn tự ghi phiên bản trong _meta

**Client gửi `server/discover`:**

```json
{
  "jsonrpc": "2.0",
  "method": "server/discover",
  "id": 1,
  "params": {
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {
        "name": "client.py",
        "version": "1.0.0"
      },
      "io.modelcontextprotocol/clientCapabilities": {}
    }
  }
}
```

**Server trả:**

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "cacheScope": "private",
    "capabilities": {
      "prompts": {
        "listChanged": true
      },
      "resources": {
        "listChanged": true,
        "subscribe": true
      },
      "tools": {
        "listChanged": true
      }
    },
    "instructions": "Tra cứu issue của dự án BookRoom. Chỉ đọc, không tạo hay sửa issue.",
    "resultType": "complete",
    "supportedVersions": [
      "2026-07-28"
    ],
    "ttlMs": 0,
    "_meta": {
      "io.modelcontextprotocol/serverInfo": {
        "name": "bookroom-issues",
        "version": "1.0.0"
      }
    }
  }
}
```

**Client gửi `tools/call`:**

```json
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "id": 2,
  "params": {
    "name": "get_issue_status",
    "arguments": {
      "issue_key": "BR-203"
    },
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {
        "name": "client.py",
        "version": "1.0.0"
      },
      "io.modelcontextprotocol/clientCapabilities": {}
    }
  }
}
```

**Server trả:**

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {
        "text": "{\"key\":\"BR-203\",\"title\":\"Nhắc lịch họp qua email\",\"status\":\"blocked\",\"assignee\":\"Hoa\",\"updated_at\":\"2026-12-23\",\"blocked_by\":\"BR-202\"}",
        "type": "text"
      }
    ],
    "isError": false,
    "resultType": "complete",
    "_meta": {
      "io.modelcontextprotocol/serverInfo": {
        "name": "bookroom-issues",
        "version": "1.0.0"
      }
    }
  }
}
```
