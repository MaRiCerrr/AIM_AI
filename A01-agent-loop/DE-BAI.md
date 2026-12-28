# A01 · Agent loop: agent gỡ lỗi CI

Đề tự soạn, dựa trên phần A01 của [roadmap Agent](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4) và yêu cầu nộp A01 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo lộ trình:** vòng lặp quan sát, gọi tool, đánh giá và dừng. **Bài mẫu:** gỡ lỗi CI.

## Bối cảnh
CI của dự án BookRoom đang đỏ, 3 trên 6 test không đạt. Team muốn agent tự đọc log, tìm nguyên nhân và sửa, nhưng không được chạy mãi, tốn token vô hạn hay báo xong khi test chưa đạt.

## Việc cần làm
Viết vòng lặp agent có giới hạn, kèm tool để đọc code, sửa code và chạy test.

## Yêu cầu
1. Có giới hạn số lượt, token và thời gian, đặt trong code chứ không nhờ model tự dừng.
2. Xử lý rõ từng stop reason, không lỗi âm thầm.
3. Dừng khi model gọi lặp mà không có tiến triển.
4. Chỉ tính là xong khi test đạt, không dựa vào lời model.
5. Dừng sớm thì vẫn trả về lý do và phần đã làm được.

## Expected outcome
Đọc log là biết agent đã làm gì ở từng lượt, dừng vì sao, và code lúc đó đã đạt test chưa.

## Nộp bài
- Link code vòng lặp agent, kèm log một lần dừng đúng giới hạn
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
