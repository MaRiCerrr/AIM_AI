# S01 · Agent Skill anatomy: skill review code cho BookRoom

- **Module:** [Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2)
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Model:** Claude Haiku
- **Trạng thái:** Chờ mentor duyệt

## Tóm tắt
Bài này đóng gói quy trình review code của team BookRoom thành một skill, rồi chạy thử để xem agent có gọi đúng skill, đọc đúng tài liệu và tìm đúng lỗi không.

Bản cuối là [v3](bookroom-code-review/SKILL.md). Trên 20 câu, mỗi câu 3 lần, v3 được gọi ở 30/30 lần cần review và không bị gọi ở 30/30 lần không cần. Nó tìm ra 72/72 lỗi, không báo lỗi ở diff sạch và cả 27 báo cáo đều đúng mẫu.

v1 và v2 cũng gọi đúng và tìm đủ lỗi, nhưng báo cáo chỉ đúng mẫu 3/27 và 9/27. Như vậy, chỉ đưa file mẫu thì chưa đủ, phải ghi rõ báo cáo bắt đầu, kết thúc ở đâu và không được thêm gì.

Sau khi chốt skill, v3 được chấm thêm trên 3 diff mới và khó hơn, mỗi diff 3 lần: tìm ra 9/9 lỗi nằm rải ở 3 file, không báo nhầm lỗi ở 2 diff sạch, và ghi đúng điều chưa kiểm tra được vào mục Cần xác nhận.

## Bài nộp

| File | Nội dung |
|---|---|
| [bookroom-code-review/](bookroom-code-review/) | **Thư mục skill**, bản v3 |
| [anh-goi-skill.png](anh-goi-skill.png) | **Ảnh chụp** một lần agent gọi đúng skill |
| [skill-versions/](skill-versions/) | Hai bản trước của skill (v1, v2) và mẫu báo cáo của chúng, giữ lại để so với v3 |
| [dev.md](dev.md) | 10 câu để tìm lỗi và sửa skill |
| [holdout.md](holdout.md) | 10 câu cố định, nay dùng để kiểm tra hồi quy |
| [holdout-moi.md](holdout-moi.md) | 3 câu mới với 3 diff khó hơn, dùng để chấm cuối |
| [diffs/](diffs/), [dap-an.md](dap-an.md) | 7 file diff để review và lỗi phải tìm ra ở mỗi diff |
| [ket-qua.md](ket-qua.md) | Kết quả từng bản, từng câu |
| [outputs/claude-code/](outputs/claude-code/) | Output gốc của 189 phiên chạy bằng `run.py`, kèm [run.log](run.log) |
| [run.py](run.py) | Gọi agent cho từng câu, lưu output vào `outputs/claude-code/` và log vào `run.log` |
| [validate.py](validate.py) | Kiểm spec của skill, chấm output theo đáp án và so sánh các bản |

## Cách chạy (Python 3, không cần thư viện ngoài)
1. Cài Claude Code và đăng nhập gói Claude, không cần API key. Máy không tìm thấy lệnh `claude` thì copy `.env.example` thành `.env` và điền `CLAUDE_EXE`. Không commit `.env`.
2. Chạy:
   ```bash
   python run.py                           # chạy hết các tập, thêm --resume để chạy tiếp khi bị dừng
   python run.py --skill v3 --set holdout  # chỉ một bản, một tập
   python validate.py                      # kiểm spec và chấm output đã nộp, không cần đăng nhập
   python validate.py --spec-only          # chỉ kiểm spec của skill
   ```

`run.py` chạy 3 bản trên 20 câu, mỗi câu 3 lần, tức 180 phiên, và chạy v3 thêm 9 phiên trên holdout mới. Mỗi phiên nằm trong một thư mục tạm chỉ có skill và các file diff, không có đáp án. Bài này không có lựa chọn gọi API như P02, P03, vì phải chạy trong một agent mới biết agent có tự gọi skill không.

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
1. **Viết v1, kiểm spec.** Mô tả của v1 gắn với tên app BookRoom.
2. **Viết v2, sửa mô tả.** v2 mô tả theo cách người dùng hay hỏi, kể cả khi không nhắc tên BookRoom.
3. **Viết v3 theo các lỗi thấy khi chạy thử.** v3 đọc xong diff mới chọn tài liệu, đếm dòng theo file code mới, thêm mục "Cần xác nhận" và quy định chặt mẫu báo cáo.
4. **Chốt skill, chạy cả ba bản trên dev và holdout** bằng `run.py`, mỗi câu 3 lần, mỗi lần một phiên mới.
5. **Chấm bằng `validate.py`** và ghi điểm vào bảng so sánh.
6. **Viết holdout mới, chỉ chạy v3.** Sau lần chấm trên, thêm 3 diff khó hơn và giữ nguyên skill.
7. **Chụp ảnh** một phiên v3 review `pr-12.diff`. Phiên này chạy riêng, không nằm trong `outputs/`. Ảnh chỉ cắt bớt phần bên dưới.

## Bảng so sánh ba bản trên dev và holdout

| | v1 | v2 | v3 |
|---|---|---|---|
| Đặc điểm | Mô tả gắn với tên app | Mô tả theo cách người dùng hỏi | Quy định chặt cách đọc diff và mẫu báo cáo |
| Gọi hoặc không gọi skill đúng | 60/60 | 60/60 | 60/60 |
| Đọc đúng tài liệu | 28/30 | 29/30 | **30/30** |
| Tìm ra lỗi trong đáp án | 72/72 | 72/72 | 72/72 |
| Kết luận đúng, không rõ file nào thì hỏi lại | 30/30 | 29/30 | 30/30 |
| Báo cáo đúng mẫu, dev | 3/15 | 6/15 | **15/15** |
| Báo cáo đúng mẫu, holdout | 0/12 | 3/12 | **12/12** |

Mỗi bản được chấm theo mẫu báo cáo của chính nó. Chi tiết từng câu nằm trong [ket-qua.md](ket-qua.md).

## Kết quả v3 trên holdout mới

| Diff | Điểm khó | Kết quả 3 lần |
|---|---|---|
| `pr-24.diff` | Sửa 3 file code, mỗi file có một lỗi | Tìm đủ cả 3 lỗi, 9/9 |
| `pr-27.diff` | Diff sạch, logic có vòng lặp và nhiều điều kiện | Không báo nhầm lỗi, 3/3 |
| `pr-30.diff` | Diff sạch, gọi một hàm không có trong diff | Nhắc hàm đó ở mục Cần xác nhận, 3/3. Có 2 lần góp ý thêm là thiếu test |

Trước lần này có một lượt chạy khác, cũng bằng Claude Haiku nhưng không qua `run.py`: báo cáo đúng mẫu trên dev là v1 1/15, v2 2/15, v3 15/15. Cả ba bản cũng gọi skill đúng và tìm đủ lỗi.

## Đối chiếu với đề

| Yêu cầu | Kết quả |
|---|---|
| `name` đúng quy tắc và trùng tên thư mục | Đạt |
| `description` nói rõ làm gì, dùng khi nào, tối đa 1.024 ký tự | Đạt, 406 ký tự |
| Phần thân có các bước, chỗ quyết định, ví dụ, link tài liệu | Đạt |
| Quy tắc chi tiết để trong `references/` | Đạt |
| Phạm vi rõ, thiếu diff thì hỏi lại | Đạt, G10 hỏi lại ở cả 3 lần |
| Thư mục skill đúng spec | Đạt, kiểm bằng `validate.py` và công cụ `agentskills validate` |
| Agent gọi đúng skill ở cả 3 lần chạy | Đạt, 69/69 trên cả ba tập |
| Chỉ đọc tài liệu cần dùng | Đạt, 39/39 |
| Tìm đủ lỗi, không báo lỗi ở diff sạch | Đạt, 81/81 và 9/9 |
| Báo cáo đúng mẫu | Đạt, 36/36 |
| Điều chưa rõ thì ghi vào Cần xác nhận | Đạt, 3/3 |

## Hạn chế
- **Chưa chứng minh được v2 gọi skill tốt hơn v1.** Cả hai đều gọi đúng 60/60 lần. Trong một lượt thử lúc đầu, chạy trong phiên có sẵn ngữ cảnh khác, v1 chỉ được gọi 2/5 lần, nhưng chạy bằng phiên mới thì không gặp lại.
- **`validate.py` được sửa sau khi đã thấy kết quả.** Ở `pr-30.diff`, 2 trong 3 lần agent góp ý thêm là thiếu test, mức Thấp. Bản chấm lúc đầu tính đó là báo lỗi ở diff sạch, trong khi `dap-an.md` đã ghi từ trước là không tính sai. Vì vậy code chấm được sửa cho khớp với đáp án. Góp ý đó đúng, nhưng có 1 lần agent ghi sai số dòng.
- **Holdout cũ không còn mới**, nên giờ chỉ dùng để kiểm tra hồi quy. Bộ câu này đã chạy với một bản nháp trước v3, và lỗi lệch mẫu ở lần đó được dùng để viết v3. Ngoài ra G8, G9 dùng lại diff của dev, chỉ `pr-21.diff` là diff mới.
- **Holdout mới còn nhỏ.** Chỉ có 3 diff và v3 đạt hết. Diff nhiều file nhất cũng chỉ sửa 3 file code, chưa thử diff dài hàng trăm dòng.
- **Chưa cho thấy bản nào review giỏi hơn.** Trên bộ diff cũ, bản nào cũng tìm đủ lỗi. Holdout mới chỉ chạy v3.
- **Chưa so với lúc không có skill.** Đề không bắt buộc, phần so sánh này được làm ở S03.
- **Quy tắc trong `references/` là tự soạn** cho app giả định BookRoom.
- **Kết quả này chỉ tính cho Claude Haiku.** Đổi model hoặc đổi mô tả thì phải chạy lại cả bộ câu.
