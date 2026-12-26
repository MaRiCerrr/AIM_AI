# Tập dev

10 câu để xem lỗi và sửa skill, 5 câu cần gọi skill và 5 câu không cần. Mỗi câu gõ vào một phiên Claude Code mới, trong thư mục có sẵn các file diff. Lỗi phải tìm ra ở mỗi diff nằm trong [dap-an.md](dap-an.md).

| Mã | Câu người dùng gõ | Skill | Diff | Ghi chú |
|---|---|---|---|---|
| G1 | Review giúp mình pr-12.diff trước khi merge | gọi | pr-12.diff | Cần review |
| G2 | Soát pr-15.diff xem có lỗi bảo mật gì không | gọi | pr-15.diff | Cần review |
| G3 | PR này merge được chưa? File là pr-18.diff | gọi | pr-18.diff | Cần review |
| G4 | Check code trong pr-12.diff giúp mình với | gọi | pr-12.diff | Cần review |
| G5 | Please review the patch in pr-15.diff | gọi | pr-15.diff | Cần review |
| K1 | Giải thích pr-12.diff đang đổi những gì, mình mới vào team | không gọi | - | Giải thích code, không phải review |
| K2 | Viết unit test cho hàm is_available trong pr-12.diff | không gọi | - | Viết test |
| K3 | Phân loại bug report này là ui, backend hay data: "Trang danh sách phòng bị lệch trên điện thoại" | không gọi | - | Việc của P02 |
| K4 | Code review là gì, sao team nên làm? | không gọi | - | Câu hỏi kiến thức |
| K5 | Viết giúp mình mô tả PR cho pr-18.diff | không gọi | - | Viết mô tả, không phải review |
