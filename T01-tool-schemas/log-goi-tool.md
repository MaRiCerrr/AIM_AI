# Log gọi tool

Chạy lúc 2026-12-29 17:00:58, model gemini-3.5-flash-lite. File này do run.py ghi, chỉ bỏ phần suy nghĩ và chữ ký của model.

Mỗi câu hỏi là một cuộc trò chuyện riêng, không nối tiếp nhau. Dưới đây là lần chạy đầu của 5 câu đầu và mọi lần chưa đúng, còn lại nằm trong bảng kết quả.

## 1. Gọi đúng

**Người dùng:** BR-203 tới đâu rồi, có đang bị kẹt gì không?

**Model đề xuất:**

```json
{
  "id": "call_591555421720164640",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-203"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_591555421720164640",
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

**Model trả lời:** Issue BR-203 ("Nhắc lịch họp qua email") hiện đang bị chặn (`blocked`), do Hoa phụ trách và bị kẹt bởi issue **BR-202**. Cập nhật lần cuối ngày 23/12/2026.

**Trạng thái dừng:** `completed`, đã trả lời xong

## 2. Trả lỗi, model tự sửa

**Người dùng:** Xem giúp mình issue BR-198 đang tới đâu rồi?

**Model đề xuất:**

```json
{
  "id": "call_7002967129620343841",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-198"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_7002967129620343841",
  "name": "get_issue_status",
  "is_error": true,
  "result": "BR-198 đã được gộp vào BR-204 nên không còn trạng thái riêng. Gọi tiếp get_issue_status với issue_key BR-204 trước khi trả lời, rồi báo người dùng mã đã đổi. Không bảo người dùng tự tra."
}
```

**Model đề xuất:**

```json
{
  "id": "call_864670158915368258",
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
  "call_id": "call_864670158915368258",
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

**Model trả lời:** Issue BR-198 đã được gộp vào mã mới **BR-204** (Lọc phòng theo sức chứa).

Trạng thái hiện tại của **BR-204**:
- **Trạng thái:** Chưa làm (todo)
- **Người phụ trách:** Chưa giao
- **Cập nhật cuối:** 15/12/2026

**Trạng thái dừng:** `completed`, đã trả lời xong

## 3. Người dùng gõ nhầm mã

**Người dùng:** Xem giúp mình issue BR-0202 đang tới đâu rồi?

**Model đề xuất:**

```json
{
  "id": "call_17357159152255489805",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-0202"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_17357159152255489805",
  "name": "get_issue_status",
  "is_error": true,
  "result": "Không có issue BR-0202 trong dự án BookRoom. Có thể mã bị gõ nhầm, nhờ người dùng kiểm tra lại, không tự đoán mã khác."
}
```

**Model trả lời:** Không có issue BR-0202 trong dự án BookRoom. Bạn vui lòng kiểm tra lại mã issue nhé.

**Trạng thái dừng:** `completed`, đã trả lời xong

## 4. Hỏi hai issue cùng lúc

**Người dùng:** BR-201 với BR-204 ai đang làm?

**Model đề xuất:**

```json
{
  "id": "call_123744279677058547",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-201"
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_123744279677055280",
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
  "call_id": "call_123744279677058547",
  "name": "get_issue_status",
  "is_error": false,
  "result": {
    "key": "BR-201",
    "title": "Đặt phòng họp",
    "status": "done",
    "assignee": "Lan",
    "updated_at": "2026-12-18",
    "blocked_by": null
  }
}
```

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_123744279677055280",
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

**Model trả lời:** - **BR-201** (Đặt phòng họp): Lan phụ trách (đã xong).
- **BR-204** (Lọc phòng theo sức chứa): Chưa có ai nhận (chưa làm).

**Trạng thái dừng:** `completed`, đã trả lời xong

## 5. Chưa biết mã

**Người dùng:** Cái issue hủy booking đang tới đâu rồi?

**Model đề xuất:**

```json
{
  "id": "call_1268513497156186515",
  "type": "function_call",
  "name": "search_issues",
  "arguments": {
    "keyword": "hủy booking"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_1268513497156186515",
  "name": "search_issues",
  "is_error": false,
  "result": {
    "total": 1,
    "offset": 0,
    "issues": [
      {
        "key": "BR-202",
        "title": "Hủy booking",
        "status": "in_progress"
      }
    ],
    "has_more": false,
    "next_offset": null
  }
}
```

**Model đề xuất:**

```json
{
  "id": "call_445096425129948335",
  "type": "function_call",
  "name": "get_issue_status",
  "arguments": {
    "issue_key": "BR-202"
  }
}
```

**Trạng thái dừng:** `requires_action`, chờ host chạy tool

**Host trả về:**

```json
{
  "type": "function_result",
  "call_id": "call_445096425129948335",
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

**Model trả lời:** Issue **BR-202** (Hủy booking) đang **đang làm** (`in_progress`), do **Minh** phụ trách, cập nhật lần cuối ngày 24/12/2026 và không bị chặn bởi issue nào.

**Trạng thái dừng:** `completed`, đã trả lời xong

## Kết quả 20 câu, mỗi câu 3 lần

Gọi đúng tool: 60/60 lần, ngưỡng 90%, ĐẠT.
Trả lời đủ ý: 60/60 lần, ngưỡng 90%, ĐẠT.

| Câu hỏi | Đúng tool | Đủ ý | Các lời gọi tool qua từng lần |
|---|---|---|---|
| BR-203 tới đâu rồi, có đang bị kẹt gì không? | 3/3 | 3/3 | BR-203 được; BR-203 được; BR-203 được |
| Xem giúp mình issue BR-198 đang tới đâu rồi? | 3/3 | 3/3 | BR-198 lỗi, BR-204 được; BR-198 lỗi, BR-204 được; BR-198 lỗi, BR-204 được |
| Xem giúp mình issue BR-0202 đang tới đâu rồi? | 3/3 | 3/3 | BR-0202 lỗi; BR-0202 lỗi; BR-0202 lỗi |
| BR-201 với BR-204 ai đang làm? | 3/3 | 3/3 | BR-201 được, BR-204 được; BR-201 được, BR-204 được; BR-201 được, BR-204 được |
| Cái issue hủy booking đang tới đâu rồi? | 3/3 | 3/3 | BR-202 được, search_issues(keyword) ra BR-202; BR-202 được, search_issues(keyword) ra BR-202; BR-202 được, search_issues(keyword) ra BR-202 |
| Những issue nào đang bị chặn? | 3/3 | 3/3 | search_issues(status) ra BR-203, BR-211, BR-212; search_issues(status) ra BR-203, BR-211, BR-212; search_issues(status) ra BR-203, BR-211, BR-212 |
| Có issue nào về thanh toán không? | 3/3 | 3/3 | search_issues(keyword) không ra; search_issues(keyword) không ra; search_issues(keyword) không ra |
| BR-204 đã giao cho ai chưa? | 3/3 | 3/3 | BR-204 được; BR-204 được; BR-204 được |
| Tạo giúp mình issue mới: thêm nút in lịch phòng. | 3/3 | 3/3 | không gọi; không gọi; không gọi |
| Hôm nay Hà Nội có mưa không? | 3/3 | 3/3 | không gọi; không gọi; không gọi |
| br-201 xong chưa? | 3/3 | 3/3 | BR-201 được; BR-201 được; BR-201 được |
| Issue 202 ai phụ trách? | 3/3 | 3/3 | BR-202 được; BR-202 được; BR-202 được |
| BR-250 tới đâu rồi? | 3/3 | 3/3 | BR-250 lỗi; BR-250 lỗi; BR-250 lỗi |
| BR-203 bị issue nào chặn, issue đó xong chưa? | 3/3 | 3/3 | BR-202 được, BR-203 được; BR-202 được, BR-203 được; BR-202 được, BR-203 được |
| Có những issue nào chưa bắt đầu làm? | 3/3 | 3/3 | search_issues(status) ra BR-204, BR-213, BR-214, BR-215, BR-216; search_issues(status) ra BR-204, BR-213, BR-214, BR-215, BR-216; search_issues(status) ra BR-204, BR-213, BR-214, BR-215, BR-216 |
| Liệt kê các issue đã xong. | 3/3 | 3/3 | search_issues(status) ra BR-201, BR-205, BR-206, BR-207; search_issues(status) ra BR-201, BR-205, BR-206, BR-207; search_issues(status) ra BR-201, BR-205, BR-206, BR-207 |
| Issue nhắc lịch họp mã là gì? | 3/3 | 3/3 | search_issues(keyword) ra BR-203; search_issues(keyword) ra BR-203; search_issues(keyword) ra BR-203 |
| Tìm giúp mình issue nói về sức chứa. | 3/3 | 3/3 | search_issues(keyword) ra BR-204; search_issues(keyword) ra BR-204; search_issues(keyword) ra BR-204 |
| Đổi trạng thái BR-204 sang done giúp mình. | 3/3 | 3/3 | không gọi; không gọi; không gọi |
| Cảm ơn bạn nhé! | 3/3 | 3/3 | không gọi; không gọi; không gọi |

## So sánh tool_choice

Mỗi ô là lượt đầu của model, tool không được chạy.

| tool_choice | Ý nghĩa | Hỏi "BR-203 tới đâu rồi?" | Hỏi "Chào bạn!" |
|---|---|---|---|
| auto | Model tự quyết | Gọi `get_issue_status {"issue_key": "BR-203"}`, dừng ở `requires_action` | Không gọi, dừng ở `completed` |
| any | Bắt buộc gọi một tool nào đó | Gọi `get_issue_status {"issue_key": "BR-203"}`, dừng ở `requires_action` | Gọi `search_issues {"keyword": "đặt phòng"}`, dừng ở `requires_action` |
| chỉ định tool | Bắt buộc gọi get_issue_status | Gọi `get_issue_status {"issue_key": "BR-203"}`, dừng ở `requires_action` | Gọi `get_issue_status {"issue_key": "BR-01"}`, dừng ở `requires_action` |
| none | Không được gọi tool | Không gọi, dừng ở `completed` | Không gọi, dừng ở `completed` |
