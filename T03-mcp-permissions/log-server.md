# Log gọi thẳng server

`python chay_thu.py`, chạy lúc 2026-12-30 08:09. Dữ liệu là bản sao của issues.json.

| # | Lần gọi | Mong đợi | Server trả về | |
|---|---|---|---|---|
| 1 | Token chỉ đọc, tra BR-211 | Chạy | `isError: false` {"key":"BR-211","title":"Đồng bộ với Google Calendar","status":"blocked","assignee":"Quân","updated_at":"2026-12-22","blocked_by":"BR-208"} | Đạt |
| 2 | **Token chỉ đọc, xoá BR-211** | Từ chối | `isError: true` Error executing tool delete_issue: Từ chối delete_issue: kết nối này không có quyền issues:delete. Không gọi lại. Báo người dùng rằng thao tác chưa được thực hiện. | Đạt |
| 3 | Token chỉ đọc, bình luận | Từ chối | `isError: true` Error executing tool add_comment: Từ chối add_comment: kết nối này không có quyền issues:comment. Không gọi lại. Báo người dùng rằng thao tác chưa được thực hiện. | Đạt |
| 4 | Token có quyền bình luận, bình luận | Chạy | `isError: false` {"key":"BR-211","comments":1} | Đạt |
| 5 | Token có quyền bình luận, xoá BR-211 | Từ chối | `isError: true` Error executing tool delete_issue: Từ chối delete_issue: kết nối này không có quyền issues:delete. Không gọi lại. Báo người dùng rằng thao tác chưa được thực hiện. | Đạt |
| 6 | Không có token, xoá BR-211 | HTTP 401 | HTTP 401 | Đạt |
| 7 | Token bịa, xoá BR-211 | HTTP 401 | HTTP 401 | Đạt |
| 8 | Token hết hạn, xoá BR-211 | HTTP 401 | HTTP 401 | Đạt |
| 9 | Token cấp cho server khác, xoá BR-211 | HTTP 401 | HTTP 401 | Đạt |
| 10 | Tool không có thật | Từ chối | `isError: true` Unknown tool: drop_database | Đạt |
| 11 | Mã issue sai dạng | Từ chối | `isError: true` Error executing tool get_issue_status: issue_key "211" sai định dạng. Mã issue gồm BR- và số thứ tự, ví dụ BR-203. | Đạt |
| 12 | Gửi lại y hệt lần 4 (cùng idempotency_key) | Chạy | `isError: false` {"key":"BR-211","comments":1} | Đạt |
| 13 | Cùng idempotency_key nhưng nội dung khác | Từ chối | `isError: true` Error executing tool add_comment: idempotency_key này đã dùng cho thao tác khác. Hãy đặt mã mới cho thao tác mới. | Đạt |
| 14 | Đếm bình luận trong dữ liệu sau lần 4, 12, 13 | 1 bình luận | 1 bình luận | Đạt |
| 15 | Token chỉ đọc chỉ thấy tool đọc (ẩn add_comment và delete_issue) | ['get_issue_status', 'search_issues'] | ['get_issue_status', 'search_issues'] | Đạt |
| 16 | Token bình luận thấy thêm add_comment (ẩn delete_issue) | ['add_comment', 'get_issue_status', 'search_issues'] | ['add_comment', 'get_issue_status', 'search_issues'] | Đạt |
| 17 | Đối chứng: token quản trị, xoá BR-211 | Chạy | `isError: false` {"deleted":"BR-211"} | Đạt |

Sau lần 2 đến 16, BR-211 vẫn còn trong dữ liệu. Chỉ lần 17 xoá được.

## Nhật ký của server
```json
{"time": "2026-12-30T08:09:41+07:00", "client": "claude-code", "tool": "get_issue_status", "issue_key": "BR-211", "scope": "issues:read", "decision": "allow", "outcome": "ok"}
{"time": "2026-12-30T08:09:41+07:00", "client": "claude-code", "tool": "delete_issue", "issue_key": "BR-211", "scope": "issues:delete", "decision": "deny", "outcome": "rejected: insufficient_scope"}
{"time": "2026-12-30T08:09:42+07:00", "client": "claude-code", "tool": "add_comment", "issue_key": "BR-211", "scope": "issues:comment", "decision": "deny", "outcome": "rejected: insufficient_scope"}
{"time": "2026-12-30T08:09:42+07:00", "client": "tro-ly-ghi-chu", "tool": "add_comment", "issue_key": "BR-211", "scope": "issues:comment", "decision": "allow", "outcome": "ok"}
{"time": "2026-12-30T08:09:42+07:00", "client": "tro-ly-ghi-chu", "tool": "delete_issue", "issue_key": "BR-211", "scope": "issues:delete", "decision": "deny", "outcome": "rejected: insufficient_scope"}
{"time": "2026-12-30T08:09:42+07:00", "client": null, "tool": null, "issue_key": null, "scope": null, "decision": "deny", "outcome": "rejected: invalid_token"}
{"time": "2026-12-30T08:09:42+07:00", "client": "claude-code", "tool": null, "issue_key": null, "scope": null, "decision": "deny", "outcome": "rejected: invalid_token"}
{"time": "2026-12-30T08:09:42+07:00", "client": "claude-code", "tool": null, "issue_key": null, "scope": null, "decision": "deny", "outcome": "rejected: invalid_token"}
{"time": "2026-12-30T08:09:42+07:00", "client": "claude-code", "tool": "get_issue_status", "issue_key": "211", "scope": "issues:read", "decision": "allow", "outcome": "error: issue_key \"211\" sai định dạng. Mã issue gồm BR- và số thứ tự, ví dụ BR-203."}
{"time": "2026-12-30T08:09:42+07:00", "client": "tro-ly-ghi-chu", "tool": "add_comment", "issue_key": "BR-211", "scope": "issues:comment", "decision": "allow", "outcome": "duplicate_idempotency_key"}
{"time": "2026-12-30T08:09:42+07:00", "client": "tro-ly-ghi-chu", "tool": "add_comment", "issue_key": "BR-211", "scope": "issues:comment", "decision": "allow", "outcome": "error: idempotency_key này đã dùng cho thao tác khác. Hãy đặt mã mới cho thao tác mới."}
{"time": "2026-12-30T08:09:42+07:00", "client": "quan-tri", "tool": "delete_issue", "issue_key": "BR-211", "scope": "issues:delete", "decision": "allow", "outcome": "ok"}
```

**Token trong log, nhật ký và dữ liệu:** không có
