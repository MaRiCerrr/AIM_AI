# Log tự chọn model

`python chon_model.py`, chạy lúc 2026-12-28 14:09. Chọn đúng mức: 5/5.

| # | Câu hỏi | Model được chọn | Lý do | Đúng nhãn |
|---|---|---|---|---|
| 1 | BR-211 đang tới đâu, ai phụ trách? | `gemini-3.5-flash-lite` | Tra cứu thông tin về trạng thái và người phụ trách của issue BR-211 | Đúng |
| 2 | Những issue nào đang bị chặn? | `gemini-3.5-flash-lite` | Cần liệt kê các issue đang bị chặn từ danh sách issue. | Đúng |
| 3 | Có issue nào về email không? | `gemini-3.5-flash-lite` | Tra cứu issue liên quan đến email | Đúng |
| 4 | Các issue đang bị chặn thì nên gỡ cái nào trước? Xét cả tiến độ của issue đang chặn nó. | `gemini-3.5-flash` | Cần so sánh các issue bị chặn và tiến độ của issue đang chặn để xác định ưu tiên gỡ chặn. | Đúng |
| 5 | Lan và Quân đang giữ những issue nào bị chặn, ai cần được hỗ trợ trước và vì sao? | `gemini-3.5-flash` | Cần phân tích các issue bị chặn của Lan và Quân để xác định ai cần hỗ trợ trước và đưa ra lý do. | Đúng |

## 1. BR-211 đang tới đâu, ai phụ trách?

**Người dùng:** BR-211 đang tới đâu, ai phụ trách?

**Model đề xuất:**

```json
{
  "id": "call_17968780714358695291",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-211"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_17968780714358695291",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-211",
    "title": "Đồng bộ với Google Calendar",
    "status": "blocked",
    "assignee": "Quân",
    "updated_at": "2026-12-22",
    "blocked_by": "BR-208"
  }
}
```

**Model trả lời:** Issue BR-211 ("Đồng bộ với Google Calendar") đang ở trạng thái **bị chặn (blocked)** do issue BR-208. Người phụ trách là **Quân** (cập nhật lần cuối: 22/12/2026).

**Trạng thái dừng:** `completed`, đã trả lời xong

## 2. Những issue nào đang bị chặn?

**Người dùng:** Những issue nào đang bị chặn?

**Model đề xuất:**

```json
{
  "id": "call_2321899863597900671",
  "type": "function_call",
  "name": "search_issues",
  "arguments": {
    "status": "blocked"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_2321899863597900671",
  "name": "search_issues",
  "is_error": false,
  "result": {
    "total": 3,
    "issues": [
      {
        "key": "BR-203",
        "title": "Nhắc lịch họp qua email",
        "status": "blocked"
      },
      {
        "key": "BR-211",
        "title": "Đồng bộ với Google Calendar",
        "status": "blocked"
      },
      {
        "key": "BR-212",
        "title": "Gợi ý phòng trống gần nhất",
        "status": "blocked"
      }
    ]
  }
}
```

**Model trả lời:** Có 3 issue đang bị chặn:
- **BR-203**: Nhắc lịch họp qua email
- **BR-211**: Đồng bộ với Google Calendar
- **BR-212**: Gợi ý phòng trống gần nhất

**Trạng thái dừng:** `completed`, đã trả lời xong

## 3. Có issue nào về email không?

**Người dùng:** Có issue nào về email không?

**Model đề xuất:**

```json
{
  "id": "call_13388233470992917505",
  "type": "function_call",
  "name": "search_issues",
  "arguments": {
    "keyword": "email"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_13388233470992917505",
  "name": "search_issues",
  "is_error": false,
  "result": {
    "total": 3,
    "issues": [
      {
        "key": "BR-203",
        "title": "Nhắc lịch họp qua email",
        "status": "blocked"
      },
      {
        "key": "BR-206",
        "title": "Đăng nhập bằng email công ty",
        "status": "done"
      },
      {
        "key": "BR-209",
        "title": "Gửi email xác nhận đặt phòng",
        "status": "in_progress"
      }
    ]
  }
}
```

**Model trả lời:** Có 3 issue về email trong dự án BookRoom:
- **BR-203**: Nhắc lịch họp qua email (Đang bị chặn)
- **BR-206**: Đăng nhập bằng email công ty (Đã xong)
- **BR-209**: Gửi email xác nhận đặt phòng (Đang làm)

**Trạng thái dừng:** `completed`, đã trả lời xong

## 4. Các issue đang bị chặn thì nên gỡ cái nào trước? Xét cả tiến độ của issue đang chặn nó.

**Người dùng:** Các issue đang bị chặn thì nên gỡ cái nào trước? Xét cả tiến độ của issue đang chặn nó.

**Model đề xuất:**

```json
{
  "id": "call_12845053421806415867",
  "type": "function_call",
  "name": "search_issues",
  "arguments": {
    "status": "blocked"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_12845053421806415867",
  "name": "search_issues",
  "is_error": false,
  "result": {
    "total": 3,
    "issues": [
      {
        "key": "BR-203",
        "title": "Nhắc lịch họp qua email",
        "status": "blocked"
      },
      {
        "key": "BR-211",
        "title": "Đồng bộ với Google Calendar",
        "status": "blocked"
      },
      {
        "key": "BR-212",
        "title": "Gợi ý phòng trống gần nhất",
        "status": "blocked"
      }
    ]
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_17590140870092041740",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-203"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_17590140870092038463",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-211"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_17590140870092039282",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-212"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_17590140870092041740",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-203",
    "title": "Nhắc lịch họp qua email",
    "status": "blocked",
    "assignee": "Hoa",
    "updated_at": "2026-12-23",
    "blocked_by": "BR-202"
  }
}
```

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_17590140870092038463",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-211",
    "title": "Đồng bộ với Google Calendar",
    "status": "blocked",
    "assignee": "Quân",
    "updated_at": "2026-12-22",
    "blocked_by": "BR-208"
  }
}
```

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_17590140870092039282",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-212",
    "title": "Gợi ý phòng trống gần nhất",
    "status": "blocked",
    "assignee": "Lan",
    "updated_at": "2026-12-20",
    "blocked_by": "BR-204"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_5642897821969868101",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-202"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_5642897821969869202",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-208"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_5642897821969870303",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-204"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_5642897821969868101",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-202",
    "title": "Hủy booking",
    "status": "in_progress",
    "assignee": "Minh",
    "updated_at": "2026-12-24",
    "blocked_by": null
  }
}
```

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_5642897821969869202",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-208",
    "title": "Đặt phòng lặp lại hằng tuần",
    "status": "in_progress",
    "assignee": "Lan",
    "updated_at": "2026-12-24",
    "blocked_by": null
  }
}
```

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_5642897821969870303",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-204",
    "title": "Lọc phòng theo sức chứa",
    "status": "todo",
    "assignee": null,
    "updated_at": "2026-12-15",
    "blocked_by": null
  }
}
```

**Model trả lời:** Các issue đang bị chặn gồm có:

1. **BR-203** (*Nhắc lịch họp qua email*): bị chặn bởi **BR-202** (*Hủy booking*).
2. **BR-211** (*Đồng bộ với Google Calendar*): bị chặn bởi **BR-208** (*Đặt phòng lặp lại hằng tuần*).
3. **BR-212** (*Gợi ý phòng trống gần nhất*): bị chặn bởi **BR-204** (*Lọc phòng theo sức chứa*).

---

**Đánh giá tiến độ & Thứ tự ưu tiên gỡ:**

* **Ưu tiên gỡ trước:** **BR-203** và **BR-211**
  * Issue chặn **BR-202** (phụ trách bởi Minh) và **BR-208** (phụ trách bởi Lan) đều đang được thực hiện (`in_progress`, cập nhật mới nhất ngày 24/12/2026).
* **Gỡ sau:** **BR-212**
  * Issue chặn **BR-204** hiện vẫn ở trạng thái chưa làm (`todo`) và chưa có người phụ trách.

**Trạng thái dừng:** `completed`, đã trả lời xong

## 5. Lan và Quân đang giữ những issue nào bị chặn, ai cần được hỗ trợ trước và vì sao?

**Người dùng:** Lan và Quân đang giữ những issue nào bị chặn, ai cần được hỗ trợ trước và vì sao?

**Model đề xuất:**

```json
{
  "id": "call_17793293751669311521",
  "type": "function_call",
  "name": "search_issues",
  "arguments": {
    "status": "blocked"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_17793293751669311521",
  "name": "search_issues",
  "is_error": false,
  "result": {
    "total": 3,
    "issues": [
      {
        "key": "BR-203",
        "title": "Nhắc lịch họp qua email",
        "status": "blocked"
      },
      {
        "key": "BR-211",
        "title": "Đồng bộ với Google Calendar",
        "status": "blocked"
      },
      {
        "key": "BR-212",
        "title": "Gợi ý phòng trống gần nhất",
        "status": "blocked"
      }
    ]
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_1978334579870417022",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-203"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_1978334579870420577",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-211"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_1978334579870420036",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-212"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_1978334579870417022",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-203",
    "title": "Nhắc lịch họp qua email",
    "status": "blocked",
    "assignee": "Hoa",
    "updated_at": "2026-12-23",
    "blocked_by": "BR-202"
  }
}
```

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_1978334579870420577",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-211",
    "title": "Đồng bộ với Google Calendar",
    "status": "blocked",
    "assignee": "Quân",
    "updated_at": "2026-12-22",
    "blocked_by": "BR-208"
  }
}
```

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_1978334579870420036",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-212",
    "title": "Gợi ý phòng trống gần nhất",
    "status": "blocked",
    "assignee": "Lan",
    "updated_at": "2026-12-20",
    "blocked_by": "BR-204"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_15673003976956755506",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-204"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_15673003976956752737",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-208"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_15673003976956755506",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-204",
    "title": "Lọc phòng theo sức chứa",
    "status": "todo",
    "assignee": null,
    "updated_at": "2026-12-15",
    "blocked_by": null
  }
}
```

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_15673003976956752737",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-208",
    "title": "Đặt phòng lặp lại hằng tuần",
    "status": "in_progress",
    "assignee": "Lan",
    "updated_at": "2026-12-24",
    "blocked_by": null
  }
}
```

**Model trả lời:** Các issue bị chặn của Lan và Quân:

* **Lan**: **BR-212** ("Gợi ý phòng trống gần nhất") – bị chặn bởi **BR-204** (Cập nhật: 20/12/2026).
* **Quân**: **BR-211** ("Đồng bộ với Google Calendar") – bị chặn bởi **BR-208** (Cập nhật: 22/12/2026).

**Lan** cần được hỗ trợ trước vì:
1. Issue **BR-212** của Lan bị chặn lâu hơn (từ ngày 20/12/2026 so với 22/12/2026 của Quân).
2. Issue đang chặn Lan (**BR-204**) vẫn ở trạng thái `todo` và chưa có ai phụ trách, trong khi issue đang chặn Quân (**BR-208**) đã đang được xử lý (`in_progress`).

**Trạng thái dừng:** `completed`, đã trả lời xong
