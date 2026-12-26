# S01 · Agent Skill anatomy: skill review code cho BookRoom

- **Module:** [Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2)
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Model:** Claude Haiku
- **Trạng thái:** Chờ mentor duyệt

## Tóm tắt
Bài này đóng gói quy trình review code của team BookRoom thành một skill, rồi chạy thử để xem agent có gọi đúng skill, đọc đúng tài liệu và tìm đúng lỗi không.

Skill có 3 bản, bản nộp là v3. Trên 20 câu, mỗi câu 3 lần, v3 được gọi ở 30/30 lần cần review và không bị gọi ở 30/30 lần không cần. Nó tìm ra 72/72 lỗi, không báo lỗi ở diff sạch và cả 27 báo cáo đều đúng mẫu.

Cả 3 bản đều gọi đúng và tìm đủ lỗi. Khác nhau rõ nhất là mẫu báo cáo: v1 đúng mẫu 1/15, v2 2/15, v3 15/15 trên cùng tập dev. Chỉ đưa file mẫu thì chưa đủ, phải ghi rõ báo cáo bắt đầu, kết thúc ở đâu và không được thêm gì.

## Bài nộp
| File | Nội dung |
|---|---|
| [bookroom-code-review/](bookroom-code-review/) | **Thư mục skill**, bản v3 |
| [anh-goi-skill.png](anh-goi-skill.png) | **Ảnh chụp** một lần agent gọi đúng skill |
| [ket-qua.md](ket-qua.md) | Kết quả từng bản, từng câu |
| [skill-versions/](skill-versions/) | Hai bản trước của skill (v1, v2), giữ lại để so với v3 |
| [test/](test/) | 20 câu thử (dev và holdout), 4 diff và đáp án |
| [output.json](output.json) | Output gốc của 120 phiên chạy |

## Cấu trúc skill

| File | Vai trò | Khi nào agent đọc |
|---|---|---|
| `SKILL.md`, phần `name` và `description` | Để agent tìm thấy và chọn skill | Luôn có sẵn |
| `SKILL.md`, phần thân | 5 bước review, cách chọn tài liệu, mức độ lỗi, ví dụ | Khi skill được gọi |
| `references/dat-phong.md` | 4 quy tắc đặt phòng | Khi diff đụng tới đặt phòng, thời gian, hủy phòng |
| `references/bao-mat.md` | 4 quy tắc bảo mật | Khi diff đụng tới API, SQL, log, thông tin khách |
| `assets/mau-bao-cao.md` | Mẫu báo cáo | Khi viết báo cáo |

Muốn dùng thì chép thư mục `bookroom-code-review` vào `.claude/skills/` của dự án, rồi mở phiên Claude Code mới.

## Cách làm
1. **Viết 3 bản, kiểm spec.** `agentskills validate` báo cả 3 hợp lệ. Thử đổi tên có chữ hoa, có hai gạch ngang liền nhau hoặc khác tên thư mục thì công cụ đều báo lỗi.
   - **v1:** mô tả gắn với tên app BookRoom.
   - **v2:** mô tả theo cách người dùng hay hỏi, kể cả khi không nhắc tên BookRoom.
   - **v3:** đọc xong diff mới chọn tài liệu, đếm dòng theo file code mới, thêm mục "Cần xác nhận" và quy định chặt mẫu báo cáo.
2. **Chạy cả 3 bản trên tập dev,** mỗi câu 3 lần, mỗi lần một phiên Claude Code mới (`claude -p --model haiku`).
3. **Chọn v3, chạy holdout,** 10 câu, mỗi câu 3 lần.
4. **Chụp ảnh** một phiên v3 review `pr-12.diff`. Phiên này chạy riêng, không nằm trong 120 phiên ở `output.json`. Ảnh chỉ cắt bớt phần bên dưới.

## Đối chiếu với đề

| Yêu cầu | Kết quả |
|---|---|
| `name` đúng quy tắc và trùng tên thư mục | Đạt |
| `description` nói rõ làm gì, dùng khi nào, tối đa 1.024 ký tự | Đạt, 406 ký tự |
| Phần thân có các bước, chỗ quyết định, ví dụ, link tài liệu | Đạt |
| Quy tắc chi tiết để trong `references/` | Đạt |
| Phạm vi rõ, thiếu diff thì hỏi lại | Đạt, G10 hỏi lại ở cả 3 lần |
| Thư mục skill đúng spec | Đạt |
| Agent gọi đúng skill ở cả 3 lần chạy | Đạt, 60/60 trên dev và holdout |
| Chỉ đọc tài liệu cần dùng | Đạt, 30/30 |
| Tìm đủ lỗi, không báo lỗi ở diff sạch | Đạt, 72/72 và 3/3 |
| Báo cáo đúng mẫu | Đạt, 27/27 |

## Hạn chế
- **Chưa chứng minh được v2 tốt hơn v1.** Hai bản cho kết quả gần như nhau. Một lượt thử trước đó, chạy trong phiên có sẵn ngữ cảnh khác, v1 chỉ được gọi 2/5 lần, nhưng chạy bằng phiên mới thì được gọi 15/15.
- **Holdout không còn mới hoàn toàn.** Bộ câu này đã chạy một lần với bản nháp trước v3, và lỗi lệch mẫu ở lần đó được dùng để viết v3. Ngoài ra G8, G9 dùng lại diff của dev, chỉ `pr-21.diff` là diff mới.
- **Diff thử ngắn và lỗi khá rõ.** Chưa thử diff dài hay nhiều file.
- **Chưa so với lúc không có skill.**
- **Quy tắc trong `references/` là tự soạn** cho app giả định BookRoom.
- **Kết quả này chỉ tính cho Claude Haiku.** Đổi model hoặc đổi mô tả thì phải chạy lại 20 câu.
