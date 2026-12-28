# A02 · Planning & state: refactor nhiều file

Đề tự soạn, dựa trên phần A02 của [roadmap Agent](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m4) và yêu cầu nộp A02 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo lộ trình:** giữ mục tiêu và trạng thái qua nhiều bước. **Bài mẫu:** refactor nhiều file.

## Bối cảnh
Dự án BookRoom có 4 file cùng tự viết lại đoạn đổi giờ "HH:MM" sang số phút, mỗi nơi một kiểu. Team muốn agent gom về một hàm chung. Việc này qua nhiều bước, nên máy tắt hay hết quota giữa chừng thì không được mất phần đã làm.

## Việc cần làm
Viết agent tự lập kế hoạch, làm từng bước và lưu tiến độ ra file, để lần chạy sau làm tiếp được.

## Yêu cầu
1. Kế hoạch và tiến độ được lưu ra file, không chỉ nằm trong cuộc trò chuyện.
2. Mỗi bước có điều kiện xong mà code tự kiểm được.
3. Bị ngắt giữa một bước thì lần sau làm tiếp từ điểm lưu gần nhất, không làm lại bước đã xong.
4. Hành động ra bên ngoài, như báo cho team, không bị lặp khi chạy tiếp.
5. Bước nào làm không xong thì lập lại kế hoạch.

## Expected outcome
Tắt ngang agent lúc đang sửa file, chạy lại đúng lệnh cũ, agent vẫn làm xong và test vẫn đạt.

## Nộp bài
- Link file kế hoạch và trạng thái, kèm log chạy tiếp sau khi dừng giữa chừng
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
