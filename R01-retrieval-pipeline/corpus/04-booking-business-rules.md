---
doc_id: booking-rules
title: Quy tắc nghiệp vụ đặt phòng họp
category: domain
audience: all-devs
version: 2.0
updated_at: 2026-12-15
owner: product-ops
---

# Quy tắc nghiệp vụ đặt phòng họp

## Khung giờ và thời lượng hợp lệ

Hệ thống chỉ cho phép đặt phòng họp trong khung giờ hoạt động **08:00 đến 20:00** (múi giờ `Asia/Ho_Chi_Minh`). Thời lượng mỗi lượt đặt **tối thiểu 30 phút** và **tối đa 4 giờ liên tiếp**. Người dùng có thể đặt trước tối đa **14 ngày** kể từ ngày hiện tại.

## Chính sách hủy và đổi lịch

Nhân viên được tự hủy booking đã xác nhận trước giờ bắt đầu ít nhất **60 phút**. Nếu còn dưới 60 phút trước giờ họp, hệ thống từ chối tự hủy và người dùng phải liên hệ lễ tân hoặc quản lý cơ sở để giải phóng phòng thủ công.

## Quy trình duyệt phòng VIP

Các phòng có nhãn `VIP` (ví dụ phòng `Boardroom A`, sức chứa từ 16 người trở lên) không tự động chuyển sang `CONFIRMED`. Khi nhân viên tạo yêu cầu đặt phòng VIP, booking ở trạng thái `PENDING_APPROVAL` và cần **quản lý có vai trò `MANAGER`** phê duyệt trong vòng 4 giờ làm việc. Nếu quá 4 giờ không được duyệt, hệ thống tự động hủy yêu cầu và gửi thông báo cho người đặt.
