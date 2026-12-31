---
doc_id: architecture
title: Kiến trúc hệ thống và cấu trúc thư mục
category: architecture
audience: backend-devs
version: 1.4
updated_at: 2026-12-10
owner: team-backend
---

# Kiến trúc hệ thống và cấu trúc thư mục

## Tổng quan kiến trúc

BookRoom được xây dựng theo kiến trúc monolith modular trên **Next.js App Router** và **TypeScript**, kết nối **PostgreSQL** qua **Prisma ORM**. Các API chính gồm `GET/POST /api/rooms`, `GET/POST /api/bookings` và `PATCH /api/bookings/:id/cancel`.

## Cấu trúc thư mục chính

- `src/app/`: chứa giao diện (App Router pages) và Route Handlers cho REST API dưới `src/app/api/`.
- `src/lib/`: chứa logic nghiệp vụ thuần (kiểm tra trùng lịch, tính thời lượng hợp lệ, định dạng thời gian theo múi giờ `Asia/Ho_Chi_Minh`) và client Prisma dùng chung.
- `prisma/`: chứa `schema.prisma`, thư mục `migrations/` và script `seed.ts`.
- `tests/`: chứa unit test và integration test chạy bằng `vitest`.

## Cơ chế chống đặt trùng phòng

Khi xử lý `POST /api/bookings`, hệ thống luôn chạy trong **Prisma transaction** để kiểm tra khoảng thời gian chồng lấn với các booking có trạng thái `CONFIRMED` hoặc `PENDING_APPROVAL` trên cùng `room_id`. Nếu phát hiện chồng lấn (`existing.start < new.end && existing.end > new.start`), API trả về mã lỗi `409 Conflict` kèm thông báo cụ thể.
