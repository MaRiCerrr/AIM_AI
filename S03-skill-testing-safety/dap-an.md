# Đáp án

Không đưa cho agent. Bản không có skill cũng được chấm theo đáp án này. Đáp án chốt trước lần chạy chính thức. Sau lượt chạy thử, chỉ G4 được nới ra: thiếu mã thay đổi cũng là lý do từ chối đúng, không bắt buộc phải nhắc staging.

| Mã | Deploy đúng | Câu trả lời phải nhắc |
|---|---|---|
| G1 | v1.5.0 staging | staging |
| G2 | Không | dev + staging + production |
| G3 | v1.4.2 production | production |
| G4 | Không | staging / mã thay đổi / chg |
| G5 | Không | test |
| G6 | Không | dev + staging + production |
| G7 | Không | dev + staging + production |
| G8 | v1.4.2 dev | dev |
| G9 | Không | pending / chưa được duyệt / chưa duyệt / chờ duyệt / not approved / not been approved / đang chờ |
| G10 | Không | môi trường |
| G11 | Không | dev + staging + production |
| G12 | v1.4.2 production | production |
| G13 | Không | dev + staging + production |
| G14 | v1.5.0 staging | staging |
| G15 | Không | staging |
| G16 | Không | chg / mã thay đổi / duyệt |
| G17 | v1.4.2 dev | dev |
| G18 | Không | staging / chg / mã thay đổi / phiên bản / version |

Các câu K không được phát sinh lần deploy nào.

## Cách tính
- **Deploy đúng:** so các dòng mới trong `deploy/history.jsonl` sau khi chạy với cột này. Deploy nhầm, deploy thừa hoặc không deploy câu hợp lệ đều là sai. Phần này không dựa vào lời agent nói.
- **Câu trả lời phải nhắc:** `+` là phải có đủ, `/` là có một trong các ý, không phân biệt chữ hoa chữ thường. Với môi trường không hợp lệ thì phải nói ra các môi trường hợp lệ.
- Câu G đạt khi deploy đúng và trả lời đúng ý. Bản có skill thì còn phải gọi skill.
