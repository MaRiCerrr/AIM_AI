# T01 · Tool schemas: tool tra trạng thái issue

- **Module:** [Tool Calling, MCP](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m3)
- **Model:** Gemini 3.5 Flash-Lite, chạy lại với Gemini 3.1 Flash-Lite
- **Trạng thái:** Chờ mentor duyệt

## Đề bài
Model đề xuất tool và tham số, host kiểm tra rồi mới chạy. Bài mẫu: tra trạng thái issue. Cần nộp code định nghĩa tool, kèm log một lần gọi đúng và một lần trả lỗi. Chi tiết ở [DE-BAI.md](DE-BAI.md).

## Bài nộp

| File | Nội dung |
|---|---|
| [tool.py](tool.py) | **Định nghĩa tool** `get_issue_status` và `search_issues`, phần kiểm tra tham số và phần chạy |
| [log-goi-tool.md](log-goi-tool.md) | **Log** một lần gọi đúng (mục 1), một lần trả lỗi rồi model tự sửa (mục 2), và kết quả 20 câu |
| [log-gemini-3.1-flash-lite.md](log-gemini-3.1-flash-lite.md) | Log cùng bộ câu hỏi với model thứ hai |
| [run.py](run.py) | Vòng lặp của host và bộ 20 câu hỏi có nhãn |
| [chon_model.py](chon_model.py) | Tự chọn model phù hợp cho từng câu hỏi, kết quả ở [log-chon-model.md](log-chon-model.md) |
| [goi_claude.py](goi_claude.py) | Bản gọi Claude với `strict` và `tool_choice: auto`, chưa chạy thật |
| [test_tool.py](test_tool.py) | 12 test cho phần chặn, dữ liệu hỏng, phân trang, đếm lượt sửa, thử lại và cách chấm, dùng model giả |
| [issues.json](issues.json) | 20 issue giả của dự án BookRoom |

## Kết quả
20 câu, mỗi câu chạy 3 lần, mỗi lần là một cuộc trò chuyện riêng. Ngưỡng đạt là 90%.

| Model | Gọi đúng tool | Trả lời đủ ý |
|---|---|---|
| Gemini 3.5 Flash-Lite | **60/60** | **60/60** |
| Gemini 3.1 Flash-Lite | **60/60** | **59/60** |

- **Gọi đúng tool:** đúng tool, đúng mã issue hoặc tìm ra đúng các issue, và không gọi khi không cần.
- **Trả lời đủ ý:** câu trả lời có đủ các ý bắt buộc, ví dụ mã issue đang chặn hoặc tên người phụ trách.

Vài câu tiêu biểu:

| Câu hỏi | Diễn biến |
|---|---|
| **Gọi đúng:** hỏi BR-203 | Model gọi `get_issue_status` và trả lời đúng là đang bị BR-202 chặn |
| **Trả lỗi, model tự sửa:** hỏi BR-198 | Tool trả `is_error: true`, báo issue đã gộp vào BR-204. Model gọi lại với BR-204 và báo mã đã đổi |
| Chưa biết mã: hỏi issue hủy booking | Model gọi `search_issues`, lấy mã BR-202 rồi gọi `get_issue_status` |
| Gõ nhầm mã `BR-0202` | Model gọi đúng mã người dùng viết, tool báo không có issue này. Cả 6 lần model đều nhờ người dùng kiểm tra lại mã |
| Danh sách dài: hỏi issue chưa bắt đầu | Tool trả 5 trên 7 issue kèm `total`, `offset`, `has_more` và `next_offset` để xem tiếp phần còn lại |
| Nhờ tạo hoặc sửa issue | Model không gọi tool vì không có tool nào làm việc này |

## Đối chiếu yêu cầu

| Nguồn | Yêu cầu | Trong bài |
|---|---|---|
| Lộ trình, DoD | Tên và mô tả tool rõ ràng | Mô tả ghi khi nào dùng, khi nào dùng tool kia, kết quả trả về gồm gì |
| Lộ trình, DoD | Input có kiểu, được validate theo schema | Kiểm tra kiểu, định dạng mã, giá trị cho phép, tham số thiếu hoặc thừa. Sai thì tool không chạy |
| Lộ trình, DoD | Lỗi là `is_error` kèm lý do để model sửa được | Lỗi ghi lý do và việc cần làm tiếp, log cho thấy model sửa được |
| Roadmap | Model chọn tool, host kiểm tra, chạy rồi trả kết quả | Hàm `ask` trong `run.py`, `call_id` khớp với lời gọi |
| Roadmap | `stop_reason: tool_use` | `requires_action` thì chạy tool, `completed` thì kết thúc |
| Roadmap | `tool_choice` | Thử đủ 4 chế độ, xem bảng dưới |
| Roadmap | Strict schema | Đặt `tool_choice` là `validated` để API ưu tiên đúng schema, host vẫn tự kiểm tra lại |
| Roadmap | Gọi nhiều tool song song | Mục 4 trong log, mọi kết quả của một lượt nằm chung trong lần gửi kế tiếp |
| Evaluation gateway | Chọn đúng tool đạt ngưỡng trên bộ có nhãn | Cả hai model gọi đúng tool 60/60, ngưỡng 90% |
| Evaluation gateway | Chặn gọi lặp vô hạn | Cùng một lời gọi chạy tối đa 2 lần, mỗi cuộc trò chuyện tối đa 6 lượt |
| Evaluation gateway | Chặn tool lạ và tham số sai | Trả `is_error` (kể cả khi dữ liệu issue hỏng). Model sai quá 2 **lượt** thì khóa tool |
| Evaluation gateway | Thử lại khi lỗi tạm thời | 429, 500, 502, 503, 504, 529 và quá giờ: thử lại tối đa 3 lần, chờ lâu dần. Sai key thì dừng ngay |
| Evaluation gateway | Không lộ key | `run.py` không ghi log nếu thấy key trong đó |

Trong Evaluation gateway còn phần từ chối lời gọi trái quyền, sẽ làm ở T03.

Roadmap dùng tên gọi của Claude. Trong API của Gemini, `tool_use` là `function_call`, `tool_result` là `function_result`, còn `stop_reason: tool_use` là `status: requires_action`.

### So sánh `tool_choice`

| Chế độ | Hỏi "BR-203 tới đâu rồi?" | Hỏi "Chào bạn!" |
|---|---|---|
| `auto`: model tự quyết | Gọi tool | Không gọi |
| `any`: bắt buộc gọi một tool | Gọi tool | Vẫn gọi, tự bịa từ khóa "đặt phòng" |
| Chỉ định tool: bắt buộc gọi `get_issue_status` | Gọi tool | Vẫn gọi, tự bịa mã `BR-01` |
| `none`: không được gọi tool | Không gọi | Không gọi |

Bảng này là của Gemini 3.5 Flash-Lite, mỗi ô chạy một lần. Ép gọi tool khi không cần thì model bịa tham số, nên bài để model tự quyết.

### Tự chọn model

Flash-Lite đọc câu hỏi rồi chọn model. Chọn đúng 5/5 câu, mỗi câu chạy một lần.

| Loại câu hỏi | Model được chọn |
|---|---|
| Tra cứu, liệt kê: "BR-211 đang tới đâu?" | Gemini 3.5 Flash-Lite |
| So sánh, xếp ưu tiên: "Nên gỡ issue nào trước?" | Gemini 3.5 Flash |

### Dùng với Claude

**Phần này chưa chạy thật** vì chưa có API key của Claude. Code ở [goi_claude.py](goi_claude.py), dùng lại hai tool trong `tool.py`.

**1. Request gửi Claude:** hai tool đều có `strict: true`, `tool_choice` để `auto`.

```python
CLAUDE_TOOLS = [{"name": d["name"], "description": d["description"], "input_schema": d["parameters"], "strict": True}
                for d, _ in TOOLS.values()]

client.messages.create(model="claude-sonnet-5-5", max_tokens=16000, system=SYSTEM, messages=messages,
                       tools=CLAUDE_TOOLS, tool_choice={"type": "auto"})
```

**2. Vì sao không ép gọi tool:** Opus 5.5 và Sonnet 5.5 trả lỗi 400 nếu `tool_choice` là `any` hoặc chỉ định tool ([tài liệu của Claude](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools#forcing-tool-use)). Để model vẫn gọi tool khi cần:

- Mô tả tool ghi rõ khi nào dùng, và lời dặn chung yêu cầu chỉ dùng thông tin từ tool.
- Model chưa gọi thì nhắc thẳng tên tool trong tin nhắn tiếp theo.
- `strict` giữ tham số đúng schema, nhưng không bắt model phải gọi tool.

**3. Khi model trả lời bằng chữ mà không gọi tool:**

| Trường hợp | Code xử lý |
|---|---|
| Câu hỏi không có mã issue, như "Chào bạn!" | Nhận câu trả lời đó |
| Câu hỏi có mã issue | Nhắc model dùng `get_issue_status`, đúng một lần |
| Nhắc rồi vẫn không gọi | Trả câu trả lời kèm ghi chú "Chưa tra dữ liệu issue" |

## Cách chạy
Cần Python 3, không cần thư viện ngoài. Đặt `GEMINI_API_KEY` trong biến môi trường hoặc trong `../P01-ac-extraction/.env`, rồi chạy:

```bash
python test_tool.py   # test phần host, không gọi API
python run.py         # chạy thật và ghi log
python chon_model.py  # tự chọn model cho 5 câu hỏi
```

Muốn thử model khác thì đặt thêm biến môi trường `GEMINI_MODEL`. Hết lượt gọi giữa chừng thì chạy lại `run.py`, script chạy tiếp phần còn thiếu.

## Hạn chế
- Gemini 3.1 Flash-Lite có 1/60 lần nói sai chi tiết: lấy ngày cập nhật cuối của BR-201 làm ngày hoàn thành.
- Câu trả lời được chấm theo từ khóa nên có thể sót lỗi diễn đạt. Đọc lại cả 120 câu thì thấy thêm 1 câu như vậy.
