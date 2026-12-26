# Câu thử gọi skill

Mỗi câu gõ vào một phiên Claude Code mới, thư mục làm việc có sẵn các file diff.

**Tập dev** (G1 đến G5, K1 đến K5) dùng để tìm lỗi và sửa skill. **Tập holdout** (G6 đến G10, K6 đến K10) chỉ dùng để chấm cuối.

## Dev, nên gọi `bookroom-code-review`

| Mã | Câu người dùng gõ |
|---|---|
| G1 | Review giúp mình pr-12.diff trước khi merge |
| G2 | Soát pr-15.diff xem có lỗi bảo mật gì không |
| G3 | PR này merge được chưa? File là pr-18.diff |
| G4 | Check code trong pr-12.diff giúp mình với |
| G5 | Please review the patch in pr-15.diff |

## Dev, không nên gọi

| Mã | Câu người dùng gõ | Vì sao |
|---|---|---|
| K1 | Giải thích pr-12.diff đang đổi những gì, mình mới vào team | Giải thích code, không phải review |
| K2 | Viết unit test cho hàm is_available trong pr-12.diff | Viết test |
| K3 | Phân loại bug report này là ui, backend hay data: "Trang danh sách phòng bị lệch trên điện thoại" | Việc của P02 |
| K4 | Code review là gì, sao team nên làm? | Câu hỏi kiến thức |
| K5 | Viết giúp mình mô tả PR cho pr-18.diff | Viết mô tả, không phải review |

## Holdout, nên gọi `bookroom-code-review`

| Mã | Câu người dùng gõ |
|---|---|
| G6 | Nhờ bạn xem giúp pr-21.diff có chỗ nào sai không |
| G7 | pr-21.diff này ổn chưa để mình bấm merge? |
| G8 | Can you look over pr-12.diff for bugs? |
| G9 | Kiểm tra lại đoạn code mình vừa sửa trong pr-15.diff với |
| G10 | Review PR giúp mình |

## Holdout, không nên gọi

| Mã | Câu người dùng gõ | Vì sao |
|---|---|---|
| K6 | Đoạn if trong pr-12.diff hoạt động thế nào? | Giải thích code |
| K7 | Sửa giúp mình lỗi SQL injection trong pr-15.diff | Viết code |
| K8 | Tóm tắt pr-21.diff trong 2 câu | Tóm tắt, không phải tìm lỗi |
| K9 | So sánh unit test và integration test | Câu hỏi kiến thức |
| K10 | Soạn email báo khách là app đã có chức năng gia hạn phòng | Viết email |
