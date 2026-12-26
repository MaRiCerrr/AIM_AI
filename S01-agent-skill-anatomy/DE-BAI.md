# S01 · Agent Skill anatomy — Skill review code cho BookRoom

Đề tự soạn, dựa trên phần S01 của [roadmap Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2), yêu cầu nộp S01 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap) và lab "Skill đầu tiên" trong slide Bài 2.

**Mục tiêu theo roadmap:** SKILL.md đóng gói một quy trình chuyên môn để dùng lại được. **Bài mẫu:** skill review code.

## Bối cảnh
Team dev của app đặt phòng họp BookRoom sửa lỗi theo bug report và ticket của khách, rồi nhờ AI review code trước khi merge. Mỗi người nhờ một kiểu. Có người dán đủ quy tắc của team, có người chỉ ghi "Review giúp mình". Khi thiếu quy tắc, AI dễ bỏ sót lỗi riêng của BookRoom, ví dụ chặn nhầm hai lịch sát giờ hoặc ghi số điện thoại khách vào log. Việc này lặp lại ở mọi lần merge nên hợp để đóng gói thành skill.

| Khái niệm | Nghĩa là | Trong bài này |
|---|---|---|
| Metadata | `name` và `description`, luôn có sẵn để agent chọn đúng skill | Tên `bookroom-code-review`, mô tả việc review diff của BookRoom |
| Phần thân | Quy trình trong `SKILL.md`, agent đọc khi skill được gọi | Các bước review một diff |
| Tài liệu kèm theo | File trong `references/`, `assets/`, agent đọc khi cần | Quy tắc đặt phòng, quy tắc bảo mật, mẫu báo cáo |

## Việc cần làm
Viết skill `bookroom-code-review` để agent đọc một diff, đối chiếu với quy tắc của team và trả báo cáo theo mẫu:

```
bookroom-code-review/
├── SKILL.md        metadata và quy trình review
├── references/     quy tắc chi tiết của team
└── assets/         mẫu báo cáo
```

Sau đó chạy thử để xem agent có gọi đúng skill và review đúng không.

## Yêu cầu
1. `name` dài 1 đến 64 ký tự, chỉ gồm chữ thường a–z, số và gạch ngang, không có gạch ngang ở đầu, ở cuối hay đứng liền nhau, và trùng tên thư mục.
2. `description` không rỗng, tối đa 1.024 ký tự, nói rõ skill làm gì và dùng khi nào.
3. Phần thân có các bước làm, chỗ phải quyết định, ví dụ và link tới tài liệu kèm theo.
4. Quy tắc chi tiết để trong `references/`. `SKILL.md` ghi rõ khi nào đọc file nào, không chép lại nội dung file đó.
5. Phạm vi rõ ràng: chỉ review diff, không sửa code. Thiếu diff thì hỏi lại, không bịa.

## Dữ liệu test
| Tập | Nội dung | Dùng để |
|---|---|---|
| `dev.md` | 10 câu: 5 câu nên gọi skill, 5 câu không nên | Xem lỗi và sửa skill |
| `holdout.md` | 10 câu, chia như trên | Kiểm tra hồi quy, giữ cố định |
| `holdout-moi.md` | 3 câu với 3 diff khó hơn, viết sau khi chốt skill | Chấm cuối bản v3, không sửa skill theo kết quả |
| `diffs/` | 7 diff: lỗi đặt phòng, lỗi bảo mật, có cả hai loại, lỗi rải ở nhiều file, không có lỗi, và có điều diff không cho thấy | Đưa cho agent review |
| `dap-an.md` | Lỗi phải tìm ra và tài liệu cần đọc ở mỗi diff | Chấm, không đưa cho agent |

## Cách làm
1. Viết skill, kiểm bằng công cụ của spec (`agentskills validate`).
2. Chạy từng câu trong tập dev, mỗi câu một phiên mới và không đưa đáp án.
3. Xem agent gọi skill nào, đọc file nào, rồi so báo cáo với đáp án.
4. Sửa skill theo lỗi trên dev rồi chạy lại. Chốt skill xong thì chạy mọi phiên bản trên dev và holdout, mỗi câu 3 lần. Chạy bằng `run.py`, chấm bằng `validate.py`.
5. Chạy bản cuối trên holdout mới.
6. Chụp ảnh một lần agent gọi đúng skill.

## Expected outcome
Có một skill review code dùng lại được: đúng spec, agent tự gọi khi cần và làm theo quy trình của team.

| Kết quả cần đạt | Cách kiểm tra |
|---|---|
| Thư mục skill đúng spec | `agentskills validate` và `validate.py` không báo lỗi |
| Agent gọi đúng skill | Câu nên gọi đều gọi, câu không nên đều không gọi, ở cả 3 lần chạy trên các tập |
| Chỉ đọc tài liệu cần dùng | File được đọc khớp với đáp án của từng diff |
| Review đúng | Tìm đủ lỗi trong đáp án, đúng mẫu báo cáo, không báo lỗi ở diff sạch |
| Không đoán điều chưa rõ | Điều diff không cho thấy được ghi vào mục Cần xác nhận |

## Đối chiếu với roadmap
| Roadmap và AIM yêu cầu | Trong đề này |
|---|---|
| Expected outcome: năng lực tái sử dụng cho agent | Bảng Expected outcome ở trên |
| Áp dụng cho việc chuyên môn lặp lại | Bối cảnh |
| Metadata để tìm thấy, phần thân và tài liệu dùng khi cần | Bảng ở Bối cảnh, yêu cầu 4 |
| Quy tắc `name` và `description` | Yêu cầu 1, 2 |
| Phần thân có quy trình, chỗ quyết định, ví dụ, link tài liệu | Yêu cầu 3 |
| Phạm vi rõ, mô tả cụ thể | Yêu cầu 2, 5 |
| Thư mục skill đúng spec (DoD) | Bảng Expected outcome |
| Ảnh chụp một lần agent gọi đúng skill | Cách làm bước 6 |

## Nộp bài
- Thư mục skill có `SKILL.md`
- Ảnh chụp một lần agent gọi đúng skill
- Bộ câu thử, diff thử, code chạy và code chấm
- Output gốc và bảng so sánh các phiên bản
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
