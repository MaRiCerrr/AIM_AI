# Bản ghi số token trước và sau khi dọn ngữ cảnh

Model Gemini 3.5 Flash-Lite, 8 log CI (mỗi log đọc nguyên văn tốn khoảng 8.500 token). Cửa sổ làm việc giả định 32.000 token, dọn khi ngữ cảnh dự kiến của lượt tới đạt 75% (24.000). Số liệu là `total_input_tokens` và `total_cached_tokens` API trả về cho từng lượt, lấy từ [log-khong-don.md](log-khong-don.md) và [log-co-don.md](log-co-don.md) (dữ liệu thô ở [run-khong-don.json](run-khong-don.json), [run-co-don.json](run-co-don.json)).

## So sánh hai chế độ

| | Không dọn | Có dọn | Chênh |
|---|---|---|---|
| Số lượt | 19 | 19 | |
| **Token vào lớn nhất một lượt** | **70.202** (219% cửa sổ, vượt) | **18.313** (57% cửa sổ) | −74% |
| **Tổng token vào cả lần chạy** | **702.887** | **236.790** | −66% |
| Số lần dọn | 0 | 3 | |
| Kiểm bằng code | 18/18 | 22/22 | cả hai đạt |

Chế độ không dọn vượt cửa sổ giả định từ lượt 9 (35.052 token) tới lượt 19, nên với một model cửa sổ 32.000 token thì lần chạy đó đã hỏng. Chế độ có dọn không lượt nào vượt cửa sổ.

## Từng lần dọn (chế độ có dọn)

Dọn là viết lại ngữ cảnh: giữ đề bài, thêm lời nhắc mục tiêu kèm `NOTES.md`, giữ lượt làm việc hiện tại. Mọi kết quả tool của các lượt trước bị bỏ hẳn.

| Lượt | Ngữ cảnh dự kiến trước khi dọn | % cửa sổ | Kết quả tool cũ bị bỏ | Token vào sau khi dọn (API đo) |
|---|---|---|---|---|
| 7 | 26.591 | 83% | 5 | 9.323 |
| 11 | 26.733 | 84% | 4 | 9.261 |
| 15 | 26.836 | 84% | 4 | 9.309 |

- Sau mỗi lần dọn còn khoảng 9.300 token, gồm đề bài, ghi chú và lượt đang làm, rồi lại tăng dần theo từng log.
- Số "dự kiến" là ước lượng của code trước khi gọi (1,8 ký tự một token), dùng để quyết định dọn. Số "sau khi dọn" là số API đo.
- Các lần dọn rơi vào 83 đến 84%, hơi trên khoảng 70 đến 80%, vì mỗi lần đọc log thêm 8.500 token nên ngữ cảnh nhảy từng bước lớn, không dừng đúng 75%.

## Prefix ổn định và prompt caching

Phần đầu mỗi lượt gọi gồm system prompt, danh sách tool và đề bài. Code băm phần này ở từng lượt: cả hai chế độ chỉ ra **một mã duy nhất** ở cả 19 lượt, tức phần đầu không đổi, và có kiểm bằng code. Lời nhắc mục tiêu và `NOTES.md` được thêm vào sau đề bài, không sửa system prompt.

| | Không dọn | Có dọn |
|---|---|---|
| Tổng token vào | 702.887 | 236.790 |
| Trong đó đọc từ cache | 620.071 (88%) | 138.509 (58%) |
| Token vào không qua cache | 82.816 | 98.281 |

Dọn làm tỉ lệ cache thấp hơn vì viết lại ngữ cảnh thì phần sau đề bài phải gửi lại: ngay sau mỗi lần dọn, lượt đó có cache bằng 0. Nhưng so với tổng token, phần không qua cache chỉ hơn khoảng 19% (98.281 so với 82.816), trong khi tổng token giảm 66% và ngữ cảnh luôn nằm trong cửa sổ. Token đọc từ cache thường tính rẻ hơn, nên về tiền hai chế độ gần nhau ở mức ngữ cảnh nhỏ này. Dọn có lợi rõ khi ngữ cảnh gần chạm giới hạn cửa sổ, chứ không phải để tiết kiệm tiền ở mức token thấp.

## Hai lần chạy trước (thử nghiệm thiết kế)

Ghi lại để thấy đã đổi gì, không dùng cho bảng so sánh:
- **Có `search_file`:** model tự dùng tool tìm theo từ khoá thay vì đọc cả file, ngữ cảnh chỉ lên 2.155 token và không cần dọn ([log-phu-co-search-file.md](log-phu-co-search-file.md)). Tool cho nạp đúng phần cần thì hiệu quả hơn dọn sau khi đã nạp, nên hai lần chạy chính bỏ `search_file` để chỉ đo tác dụng của việc dọn.
- **Dọn tại chỗ từng kết quả một (ngưỡng 12.000 token):** tổng token giảm nhưng token không qua cache tăng 61% (82.866 lên 133.180), vì sửa giữa lịch sử làm mất cache phía sau. Đã đổi sang viết lại ngữ cảnh khi đạt 75% cửa sổ.
