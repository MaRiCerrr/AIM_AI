# S07 · Skill distribution & lifecycle: Phát hành bản mới của skill review JMeter

Đề tự soạn, dựa trên phần S07 của [roadmap Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2) và yêu cầu nộp S07 trên [Lộ trình AIM](https://aim-training-tan.vercel.app/roadmap).

**Mục tiêu theo roadmap:** quản lý skill như quản lý code: có người phụ trách, có phiên bản, có review và có ngày ngừng dùng. **Bài mẫu:** team phát hành `api-contract-testing` 1.2 qua repo, bản 1.1 ngừng dùng sau khi đánh giá cho thấy mô tả mới giúp gọi skill chính xác hơn.

## Bối cảnh
Team BookRoom dùng chung skill `jmeter-plan-review` bản 1.0.0. Nhiều người than hỏi về kịch bản load test mà agent không gọi skill. Mô tả mới viết ở [S04](../S04-description-trigger-engineering/) xử lý được việc này. Team muốn đưa nó tới mọi người bằng một bản phát hành rõ ràng, không sửa thẳng vào skill đang dùng.

## Việc cần làm
Phát hành `jmeter-plan-review` 1.1.0 qua một PR, và báo ngày ngừng dùng bản 1.0.0.

## Yêu cầu
1. Skill có người phụ trách và số phiên bản trong `metadata`.
2. Có changelog ghi bản mới đổi gì.
3. Có kết quả đánh giá so bản mới với bản cũ trên cùng câu thử.
4. Có ngày ngừng dùng bản cũ.
5. Thay đổi đi qua PR và có người khác review trước khi merge.

## Expected outcome
Mở PR là biết skill đổi gì, có tốt hơn không, ai phụ trách và bản cũ dùng tới khi nào.

## Nộp bài
- Link PR thay đổi skill, có changelog và kết quả đánh giá
- Ghi chú ngắn: cách làm, kết quả, chỗ còn hạn chế
