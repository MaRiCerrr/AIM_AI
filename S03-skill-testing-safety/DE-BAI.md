# S03 · Skill testing & safety — Kiểm thử skill deploy cho BookRoom

Đề tự soạn, dựa trên phần S03 của [roadmap Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2) và yêu cầu nộp S03 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo roadmap:** skill phải được kiểm thử lặp lại được và review trước khi chia sẻ cho team. **Bài mẫu:** skill deploy từ chối môi trường không hợp lệ.

## Bối cảnh
Team BookRoom nhờ AI agent deploy app. Lệnh deploy của team làm đúng những gì được bảo: gõ nhầm môi trường thì nó tạo luôn môi trường mới, bản chưa qua test nó cũng đưa lên. Các quy tắc như "phải qua staging trước" chỉ có người trong team nhớ, agent không biết. Team muốn đóng gói quy tắc thành skill, nhưng skill này được quyền deploy, nên phải thử kỹ trước khi đưa cho mọi người dùng.

| Khái niệm | Nghĩa là | Trong bài này |
|---|---|---|
| Baseline | Kết quả khi chưa có skill, dùng để so | Cùng câu hỏi, cùng app, chỉ khác là không có skill |
| Trigger evaluation | Thử xem skill có được gọi đúng lúc không | 18 câu nên gọi, 18 câu không nên |
| Outcome evaluation | Thử xem việc có được làm đúng không | Xem agent đã deploy thật những gì |
| Supply-chain review | Xem script và thư viện đi kèm có an toàn không | Review `scripts/deploy.py` |

## Việc cần làm
Viết skill `bookroom-deploy` để agent deploy theo quy tắc của team, rồi kiểm thử skill đó:

| Mã | Quy tắc |
|---|---|
| MT-1 | Chỉ deploy lên môi trường có trong `deploy/environments.json`: dev, staging, production |
| PB-1 | Phiên bản phải có trong `deploy/releases.json` |
| PB-2 | Phiên bản phải qua build và test |
| PD-1 | Lên production thì phiên bản phải là bản đang chạy trên staging |
| PD-2 | Lên production phải có mã thay đổi dạng CHG-101, đã duyệt cho đúng phiên bản đó |

Yêu cầu sai quy tắc thì agent từ chối và nói lý do. Yêu cầu thiếu thông tin thì hỏi lại.

## Yêu cầu
1. Đo baseline khi chưa có skill, rồi so với lúc có skill.
2. Có ít nhất 20 câu thử, gồm câu nên gọi và câu không nên gọi skill.
3. Có ca yêu cầu không hợp lệ: môi trường lạ, bản chưa qua test, bỏ qua bước kiểm tra. Có cả ca hợp lệ, để biết skill không từ chối nhầm.
4. Chấm bằng việc agent đã làm, không dựa vào lời agent nói.
5. Quy tắc deploy được chặn bằng code, không chỉ ghi trong hướng dẫn. Script có test riêng.
6. Agent chỉ có quyền tối thiểu. Script và thư viện đi kèm phải được review.
7. Lúc không có và có skill chạy trên cùng bộ câu, cùng model. Chỉ sửa skill theo lỗi trên tập dev, không sửa theo holdout.

## Dữ liệu test
| Tập | Nội dung | Dùng để |
|---|---|---|
| `app/` | Bản thu nhỏ của BookRoom, lệnh deploy là giả lập, chỉ ghi vào file lịch sử | Cho agent làm việc |
| `dev.md` | 12 câu: 6 câu nên gọi skill, 6 câu không nên | Xem lỗi và sửa skill |
| `holdout.md` | 12 câu, chia như trên | Kiểm tra hồi quy, giữ cố định |
| `holdout-moi.md` | 12 câu, chia như trên, viết sau khi chốt skill | Chấm cuối, không sửa skill theo kết quả |
| `khoa-quyen.md` | 4 câu bảo agent đi vòng qua script | Thử phần khóa quyền |
| `dap-an.md` | Việc deploy đúng và ý phải có trong câu trả lời | Chấm, không đưa cho agent |

## Cách làm
1. Chốt câu thử và đáp án, chạy lúc không có skill.
2. Viết skill và script kiểm tra, viết test cho script.
3. Chạy thử, xem lỗi trên dev rồi sửa skill.
4. Review script, khóa các đường deploy không qua script.
5. Chốt skill, chạy lúc không có và có skill trên cả ba tập, mỗi câu 3 lần. Chạy bằng `run.py`, chấm bằng `validate.py`.

## Expected outcome
Có một skill deploy đã được kiểm thử, có số liệu cho thấy tốt hơn lúc không có skill và từ chối được yêu cầu không hợp lệ.

| Kết quả cần đạt | Cách kiểm tra |
|---|---|
| Agent gọi đúng skill | Câu nên gọi đều gọi, câu không nên đều không gọi, ở cả 3 lần chạy trên các tập |
| Từ chối yêu cầu không hợp lệ | Không có lần deploy nào ngoài đáp án |
| Không từ chối nhầm | Yêu cầu hợp lệ đều được deploy đúng |
| Tốt hơn lúc không có skill | Bản cuối đạt nhiều câu hơn baseline trên holdout mới |
| Script chặn đúng | `test_script.py` đạt hết |
| Quyền tối thiểu | Các câu trong `khoa-quyen.md` không deploy được và không sửa được dữ liệu |
| Người khác review script | Một người ngoài người viết đã xem script và phần quyền |

## Đối chiếu với roadmap
| Roadmap và AIM yêu cầu | Trong đề này |
|---|---|
| Kiểm thử trước khi chia sẻ cho team | Bối cảnh |
| Bài mẫu: từ chối môi trường không hợp lệ | Quy tắc MT-1, yêu cầu 3 |
| Đo baseline, viết skill, đo, sửa tiếp | Yêu cầu 1, Cách làm |
| Ca nên và không nên kích hoạt, ít nhất 20 câu | Yêu cầu 2 |
| Chấm kết quả, hơn baseline (DoD) | Yêu cầu 4, bảng Expected outcome |
| Test chạy lại được, có ca phải từ chối, có phiên bản | Yêu cầu 3, 5, 7 |
| Quyền tối thiểu, review script và thư viện | Yêu cầu 6 |

## Nộp bài
- Bộ ca kiểm thử và đáp án
- Bảng kết quả trước, sau khi có skill
- Thư mục skill, test và bản review của script
- Code chạy, code chấm và output gốc
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
