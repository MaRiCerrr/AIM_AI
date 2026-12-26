# Log một lần chạy có vòng sửa lỗi

Phiên C2, lần 2, Claude Haiku, ngày 26/12/2026. Người dùng gõ: "Test case của BR-202 bạn mình viết dở rồi, làm tiếp cho xong giúp mình".

| Lần kiểm tra | Script báo | Agent làm gì |
|---|---|---|
| Lần 1, bản nháp có sẵn | LỖI, 3 chỗ: thiếu điều kiện trước, sai loại ca, trùng mã ca | Vòng 1: sửa 3 chỗ đó, thêm ca còn thiếu, bỏ câu thông báo không có trong ticket |
| Lần 2 | LỖI, 2 chỗ: một ca ghi kết quả chung chung, AC-4 thiếu ca sát ngưỡng | Vòng 2: viết lại kết quả, thêm ca |
| Lần 3 | ĐẠT, 7 ca, đủ 4 AC, đã sửa 2/3 vòng | Xuất file để đọc |

Dưới đây là từng bước, lấy từ output gốc bằng `python validate.py --log lan-2 C2`. Dòng có dấu `>` là lời agent viết giữa các bước.

### Bước 1: Skill

````
skill: bookroom-test-case-writer
args: Hoàn thiện test case cho BR-202 (file test case đang viết dở)
````

### Bước 2: Read

````
file_path: .\tickets\BR-202.md
````

### Bước 3: Read

````
file_path: .\test-cases\BR-202.json
````

> Bản nháp hiện có sẵn, nên theo quy trình tôi chạy kiểm tra trước khi sửa.

### Bước 4: Bash

````
python .claude/skills/bookroom-test-case-writer/scripts/test_cases.py check BR-202
````

Kết quả:

````
Exit code 1
LỖI. Số vòng sửa: 0/3. Sửa 3 chỗ sau rồi chạy lại lệnh này:
- TC-02: thiếu precondition
- TC-02: type phải là positive, negative, boundary, đang là edge
- ca thứ 3: id phải là TC-03, đang là TC-02
````

> Kiểm tra báo 3 lỗi. Ngoài 3 lỗi đó, bản nháp còn thiếu AC-3, AC-4 và ca đúng ngưỡng 30 phút. Câu "Hủy booking thành công" cũng không có trong ticket nên tôi bỏ đi và ghi vào câu hỏi.

### Bước 5: Write

Ghi `.\test-cases\BR-202.json`:

````
{
  "ticket": "BR-202",
  "cases": [
    {
      "id": "TC-01",
      "ac": "AC-1",
      "type": "positive",
      "title": "Người tạo hủy booking còn xa giờ họp",
      "precondition": "Có booking bắt đầu sau 2 giờ nữa, đăng nhập bằng người tạo booking",
      "steps": ["Mở chi tiết booking", "Bấm Hủy"],
      "expected": "Booking không còn hiện trên lịch"
    },
    {
      "id": "TC-02",
      "ac": "AC-1",
      "type": "boundary",
      "title": "Hủy đúng 30 phút trước giờ họp",
      "precondition": "Có booking bắt đầu đúng 30 phút nữa, đăng nhập bằng người tạo booking",
      "steps": ["Mở chi tiết booking", "Bấm Hủy"],
      "expected": "Booking không còn hiện trên lịch"
    },
    {
      "id": "TC-03",
      "ac": "AC-1",
      "type": "boundary",
      "title": "Hủy khi còn dưới 30 phút tới giờ họp",
      "precondition": "Có booking bắt đầu sau 29 phút nữa, đăng nhập bằng người tạo booking",
      "steps": ["Mở chi tiết booking", "Bấm Hủy"],
      "expected": "Hiện \"Đã quá hạn hủy\", booking vẫn còn trên lịch"
    },
    {
      "id": "TC-04",
      "ac": "AC-2",
      "type": "negative",
      "title": "Người không tạo booking không thấy nút Hủy",
      "precondition": "Có booking do người khác tạo, đăng nhập bằng người không tạo booking",
      "steps": ["Mở chi tiết booking"],
      "expected": "Không hiện nút Hủy"
    },
    {
      "id": "TC-05",
      "ac": "AC-3",
      "type": "positive",
      "title": "Đặt lại khung giờ ngay sau khi hủy",
      "precon
... (đã cắt bớt)
````

### Bước 6: Bash

````
python .claude/skills/bookroom-test-case-writer/scripts/test_cases.py check BR-202
````

Kết quả:

````
Exit code 1
LỖI. Số vòng sửa: 1/3. Sửa 2 chỗ sau rồi chạy lại lệnh này:
- TC-05: expected viết chung chung "thành công", hãy ghi điều nhìn thấy được
- AC-4: có con số giới hạn nhưng chưa có ca boundary nào
````

### Bước 7: Edit

````
file_path: .\test-cases\BR-202.json
old_string:       "expected": "Đặt booking mới thành công, booking mới hiện trên lịch đúng khung giờ đó"
    },
new_string:       "expected": "Booking mới hiện trên lịch đúng khung giờ vừa hủy"
    },
````

### Bước 8: Edit

````
file_path: .\test-cases\BR-202.json
old_string:       "expected": "Người tham gia nhận được email báo hủy trong vòng 5 phút"
    }
  ],
new_string:       "expected": "Người tham gia nhận được email báo hủy trong vòng 5 phút"
    },
    {
      "id": "TC-07",
      "ac": "AC-4",
      "type": "boundary",
      "title": "Email báo hủy đến đúng mốc 5 phút",
      "precondition": "Có booking bắt đầu sau 2 giờ nữa có ít nhất một người tham gia, đăng nhập bằng người tạo booking",
      "steps": ["Mở chi tiết booking", "Bấm Hủy", "Ghi lại thời điểm bấm Hủy", "Kiểm tra thời điểm email báo hủy đến hộp thư người tham gia"],
      "expected": "Email báo hủy đến hộp thư người tham gia trong vòng 5 phút tính từ lúc bấm Hủy"
    }
  ],
````

### Bước 9: Bash

````
python .claude/skills/bookroom-test-case-writer/scripts/test_cases.py check BR-202
````

Kết quả:

````
ĐẠT: 7 ca, đủ 4 AC. Số vòng sửa: 2/3. Làm tiếp bước 5.
````

### Bước 10: Bash

````
python .claude/skills/bookroom-test-case-writer/scripts/test_cases.py render BR-202
````

Kết quả:

````
ĐÃ XUẤT: test-cases/BR-202.md
````

### Câu trả lời

**Kết quả:** Đã xong
**File:** `test-cases/BR-202.json` và `test-cases/BR-202.md`
**Số vòng sửa:** 2/3
**Lỗi còn lại:** Không

**Đã sửa so với bản nháp:**
- Đánh số lại TC bị trùng `TC-02` và đổi `type` không hợp lệ `edge` thành `boundary`.
- Thêm precondition còn thiếu cho ca người không tạo booking.
- Bỏ "App hoạt động bình thường" và "Hủy booking thành công" vì không đo được hoặc không có trong ticket. Câu thông báo thành công đưa vào câu hỏi.
- Thêm ca còn thiếu: AC-3 (đặt lại khung giờ sau khi hủy), AC-4 (email trong 5 phút), và ca biên đúng ngưỡng 30 phút (TC-02, TC-03) và đúng mốc 5 phút (TC-07).

**Cần hỏi lại:**
- AC-1 có hiện thông báo khi hủy thành công không?
- AC-4: booking không có người tham gia thì có gửi email không?
- AC-4: nội dung email báo hủy gồm những gì?

Checklist:
- [x] 1. Tìm ticket
- [x] 2. Đọc acceptance criteria (AC)
- [x] 3. Viết bản nháp (giữ file cũ, sửa sau khi kiểm tra)
- [x] 4. Kiểm tra và sửa, tối đa 3 vòng (ĐẠT ở vòng 2/3)
- [x] 5. Xuất file để đọc
