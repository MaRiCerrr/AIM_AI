---
doc_id: git-pr-ci
title: Quy trình Git, Pull Request và CI
category: process
audience: all-devs
version: 1.1
updated_at: 2026-12-05
owner: team-lead
---

# Quy trình Git, Pull Request và CI

## Quy tắc branch và commit

Không commit trực tiếp lên nhánh `main`. Mỗi nhiệm vụ tạo nhánh mới theo dạng `feat/<ma-ticket>-<ten-ngan>` hoặc `fix/<ma-ticket>-<ten-ngan>`. Message commit viết ngắn gọn bằng **tiếng Việt có dấu**, theo định dạng `<mã ticket>: <việc đã làm>`.

## Checklist trước khi mở Pull Request

Trước khi mở PR, dev cần tự chạy đủ bộ kiểm tra local: `npm run lint`, `npm run typecheck`, `npm test` và `npm run build`. Mô tả PR phải nêu rõ lý do thay đổi, cách tự kiểm thử và ảnh chụp màn hình nếu có thay đổi giao diện.

## Pipeline CI và yêu cầu review

GitHub Actions tự động chạy 4 job song song trên mỗi PR: lint, typecheck, unit test (Vitest) và production build. Một PR chỉ được merge vào `main` khi tất cả 4 job CI đều xanh và có ít nhất **1 lượt Approve** từ maintainer của module tương ứng. Tuyệt đối không force-push lên `main` hoặc nhánh dùng chung.
