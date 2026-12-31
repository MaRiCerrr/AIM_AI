---
doc_id: local-setup
title: Hướng dẫn cài đặt môi trường local
category: onboarding
audience: all-devs
version: 1.2
updated_at: 2026-12-01
owner: team-platform
---

# Hướng dẫn cài đặt môi trường local

## Yêu cầu phần mềm

Mọi thành viên mới cần cài đặt **Node.js 20 LTS**, **npm 10+**, **Git 2.40+** và **PostgreSQL 16** (hoặc dùng Docker Compose để chạy database). Không sử dụng Node 18 vì Next.js App Router và Prisma trong dự án yêu cầu Node 20 trở lên.

## Các bước khởi chạy lần đầu

1. Clone repository nội bộ và cài dependency bằng `npm install`.
2. Sao chép file mẫu `.env.example` thành `.env.local`, sau đó điền `DATABASE_URL` trỏ tới database local `bookroom_dev` và `AUTH_SECRET` (tối thiểu 32 ký tự ngẫu nhiên).
3. Chạy lệnh migrate schema bằng `npx prisma migrate dev`, rồi tạo dữ liệu phòng họp mẫu bằng `npx prisma db seed`.
4. Khởi động server phát triển bằng `npm run dev`. Ứng dụng chạy mặc định tại `http://localhost:3000`.

## Tài khoản dev mặc định sau khi seed

Sau khi chạy seed, database local có sẵn hai tài khoản thử nghiệm (chỉ tồn tại ở môi trường dev): tài khoản nhân viên `member@bookroom.local` để đặt/hủy phòng thường, và tài khoản quản lý `manager@bookroom.local` để duyệt yêu cầu đặt phòng VIP. Không được commit file `.env.local` hay mật khẩu thật lên Git.
