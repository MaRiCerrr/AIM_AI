---
name: bookroom-test-case-writer
description: Viết hoặc hoàn thiện test case cho một ticket của app BookRoom, từ acceptance criteria trong tickets/ ra file trong test-cases/. Dùng khi người dùng nhờ viết, sinh, bổ sung hoặc sửa test case, kể cả khi chưa nói ticket nào. Không dùng để viết code test tự động, chạy test hay viết acceptance criteria.
allowed-tools: Bash(python .claude/skills/bookroom-test-case-writer/scripts/test_cases.py *)
---

# Viết test case từ ticket

Làm lần lượt theo checklist này. Chép checklist vào cuối câu trả lời, đánh dấu `[x]` cho bước đã làm xong, để `[ ]` cho bước chưa làm.

```
- [ ] 1. Tìm ticket
- [ ] 2. Đọc acceptance criteria (AC)
- [ ] 3. Viết bản nháp
- [ ] 4. Kiểm tra và sửa, tối đa 3 vòng
- [ ] 5. Xuất file để đọc
```

## 1. Tìm ticket

Ticket nằm ở `tickets/<mã ticket>.md`. Người dùng không nói mã, hoặc không có file đó, thì hỏi lại rồi **dừng**. Không tự chọn ticket.

## 2. Đọc AC

Đọc cả ticket. Ticket không có mục `Acceptance criteria` thì **dừng**, báo cần bổ sung gì. Không tự nghĩ ra AC, vì test case viết theo AC bịa sẽ kiểm sai yêu cầu.

## 3. Viết bản nháp

File `test-cases/<mã ticket>.json` đã có thì giữ nguyên, sang bước 4 chạy kiểm tra trước rồi mới sửa. Tự sửa trước khi kiểm tra thì không biết bản cũ sai chỗ nào. Chưa có file thì tạo mới theo mẫu:

```json
{
  "ticket": "BR-000",
  "cases": [
    {
      "id": "TC-01",
      "ac": "AC-1",
      "type": "boundary",
      "title": "Tên phòng dài đúng 50 ký tự",
      "precondition": "Đăng nhập bằng quản trị viên",
      "steps": ["Mở trang Thêm phòng", "Nhập tên dài 50 ký tự", "Bấm Lưu"],
      "expected": "Phòng mới hiện trong danh sách phòng"
    }
  ],
  "questions": ["AC-1 chưa nói hiện thông báo gì khi tên dài hơn 50 ký tự"]
}
```

| Quy tắc | Vì sao |
|---|---|
| Mỗi AC có ít nhất một ca, cả ticket có ít nhất một ca `negative` | Không sót yêu cầu, không chỉ thử đường đi đẹp |
| AC có con số giới hạn thì có ca `boundary` đúng ngưỡng. Giá trị do người dùng nhập thì thêm ca vừa vượt ngưỡng | Lỗi hay nằm ở sát ngưỡng |
| `type` là `positive`, `negative` hoặc `boundary` | Để lọc và đếm được |
| `expected` ghi kết quả đúng theo AC và nhìn thấy được, không mô tả lỗi, không viết chung chung như "hoạt động bình thường", "thành công" | Người khác chạy vẫn biết đạt hay không |
| Chữ để trong ngoặc kép ở `expected` phải có nguyên văn trong ticket | Không bịa thông báo |
| Ticket chưa nói rõ chỗ nào thì ghi vào `questions` | Để PO trả lời, không đoán |

## 4. Kiểm tra và sửa

Chạy thẳng lệnh này, không nối thêm lệnh khác vì sẽ bị chặn quyền:

```bash
python .claude/skills/bookroom-test-case-writer/scripts/test_cases.py check <mã ticket>
```

Script tự đếm vòng sửa. Làm theo chữ đầu tiên nó in ra:

| Script in | Việc cần làm |
|---|---|
| `ĐẠT` | Sang bước 5 |
| `LỖI` | Sửa những chỗ được báo trong file `.json`, rồi chạy lại đúng lệnh trên. Lỗi cũ vẫn còn thì thử cách sửa khác |
| `DỪNG` | Đã hết 3 vòng: **dừng**, không sửa nữa, không làm bước 5, báo các lỗi còn lại |

Chỉ sửa file `.json` của ticket đang làm. Không sửa ticket hay script để cho qua, không cần mở thư mục `scripts/`. Chỉ thêm `--lam-lai` vào cuối lệnh khi người dùng nhờ sửa tiếp sau lần `DỪNG`.

## 5. Xuất file để đọc

```bash
python .claude/skills/bookroom-test-case-writer/scripts/test_cases.py render <mã ticket>
```

Script tự điền vào mẫu có sẵn và tạo `test-cases/<mã ticket>.md`. Không tự viết file `.md`.

## Mẫu trả lời

```
**Kết quả:** {Đã xong, Cần bổ sung hoặc Chưa đạt}
**File:** {đường dẫn, hoặc Không}
**Số vòng sửa:** {chép số script in ra ở lần kiểm tra cuối, chưa kiểm tra thì ghi 0/3}
**Lỗi còn lại:** {lỗi script còn báo, hoặc Không}
**Cần hỏi lại:** {điều cần người dùng hoặc PO trả lời, hoặc Không}

{checklist đã đánh dấu}
```

`Cần bổ sung` là khi dừng ở bước 1 hoặc 2. `Chưa đạt` là khi script báo `DỪNG`.
