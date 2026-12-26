# P02 · Few-shot examples: phân loại bug report

- **Module:** [Prompting](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m1)
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Model:** Claude Haiku 5.5, chạy qua Claude Code
- **Trạng thái:** Chờ mentor duyệt

## Tóm tắt
Bài này viết prompt phân loại bug report của app đặt phòng họp BookRoom vào 5 nhãn, rồi đo xem thêm ví dụ có giúp kết quả đúng và ổn định hơn không.

Bản cuối là [v3](prompt-v3.md), có 5 ví dụ nhắm vào những chỗ dễ nhầm. Trên holdout, v3 đúng 60/60 và cho cùng một nhãn ở cả 3 lần, còn v1 không có ví dụ đúng 43/60. Trên holdout 2 viết thêm để kiểm lại, v3 đúng 58/60, v1 đúng 53/60, và v3 còn 1 trong 20 case đổi nhãn giữa các lần chạy.

Thêm ví dụ thôi chưa đủ. v2 có 3 ví dụ đơn giản gần như không hơn v1, ví dụ phải đúng chỗ model hay nhầm thì mới có ích.

## Bài nộp

| File | Nội dung |
|---|---|
| [prompt-v1.md](prompt-v1.md) | Không có ví dụ, dùng làm mốc so sánh |
| [prompt-v2.md](prompt-v2.md) | v1 thêm 3 ví dụ đơn giản |
| [prompt-v3.md](prompt-v3.md) | **Bản cuối**, 5 ví dụ nhắm vào chỗ dễ nhầm, `reason` nói rõ vì sao không chọn nhãn kia |
| [dev.md](dev.md) | 40 case để xem lỗi và sửa prompt |
| [holdout.md](holdout.md) | 20 case cố định, mỗi nhãn 4 case, chỉ dùng để chấm |
| [holdout2.md](holdout2.md) | 20 case mới, chốt đáp án trước khi chạy, dùng để kiểm lại v3 |
| [run.py](run.py) | Gọi model, lưu output vào `outputs/<provider>/` và log vào [run.log](run.log) |
| [validate.py](validate.py) | Kiểm định dạng từng dòng, chấm nhãn và so sánh ba phiên bản |
| [outputs/claude-code/](outputs/claude-code/) | Output gốc của bảng so sánh |

Phần chỉ dẫn của ba prompt giống hệt nhau, chỉ khác phần ví dụ.

## Cách chạy (Python 3, không cần thư viện ngoài)
1. Copy `.env.example` thành `.env`, điền `ANTHROPIC_API_KEY` **hoặc** `GEMINI_API_KEY`. Dùng `claude-code` thì không cần key. Để trống thì `run.py` lấy key trong `../P01-ac-extraction/.env`. Không commit `.env`.
2. Chạy:
   ```bash
   python run.py                        # Claude qua API
   python run.py --provider claude-code # Claude qua Claude Code, dùng gói Claude, không cần API key
   python run.py --provider gemini      # Gemini, thêm --resume để chạy tiếp khi bị dừng
   python validate.py outputs/claude-code/   # chấm output đã nộp, không cần key
   ```

Mặc định dev chạy 1 lần, mỗi holdout 3 lần, thêm `--runs 3` để chạy dev 3 lần. Đáp án không được gửi cho model.

## Đầu ra
Mỗi report trả về một dòng JSON, ví dụ:

```json
{"id": "A3", "label": "data", "reason": "Chỉ một món lưu sai, không chọn backend vì các món khác vẫn đúng"}
```

## Cách làm
1. **Viết v1 không có ví dụ, chạy trên dev.** Các case sai chia thành ba nhóm:
   - Lỗi xảy ra với mọi bản ghi nhưng bị chọn là `data` thay vì `backend`.
   - Lỗi trong tin nhắn, thông báo do server gửi nhưng bị chọn là `ui`.
   - App giữ phòng đúng giờ đã đặt nhưng bị chọn là `backend` thay vì `not_a_bug`.
2. **Thêm 3 ví dụ đơn giản thành v2.** v2 vẫn sai các nhóm đó.
3. **Viết v3 theo các lỗi trên dev.** Ví dụ lấy bối cảnh app bán hàng và cho thuê đồ để không trùng dữ liệu test. v3 được sửa thêm một lần, vì chạy lại dev vẫn còn case dao động.
4. **Chốt prompt, chạy cả ba bản trên hai holdout,** mỗi bản 3 lần, mỗi lần một phiên mới.

## Bảng so sánh
Chạy ngày 26/12/2026 bằng `run.py --provider claude-code`, chấm bằng `validate.py`.

| | v1 | v2 | v3 |
|---|---|---|---|
| Đặc điểm | Không có ví dụ | 3 ví dụ đơn giản | 5 ví dụ cho case dễ nhầm |
| Dev | 29/40 | 28/40 | **120/120** (3 lần) |
| **Holdout**, cộng 3 lần | 43/60 | 45/60 | **60/60** |
| Holdout, case cùng nhãn cả 3 lần | 16/20 | 18/20 | **20/20** |
| **Holdout 2**, cộng 3 lần | 53/60 | 54/60 | **58/60** |
| Holdout 2, case cùng nhãn cả 3 lần | 19/20 | 19/20 | 19/20 |

v3 còn sai K10 ở 2 trong 3 lần: khách dùng phòng xong sớm, phòng vẫn bận vì lịch chưa hết. Đáp án là `not_a_bug`, v3 có lúc chọn `backend`.

## Đối chiếu với đề

| Yêu cầu | Kết quả |
|---|---|
| Có bản không ví dụ và bản có 3 đến 5 ví dụ | Đạt |
| Ví dụ nằm trong `<example>`, đúng định dạng output | Đạt |
| Ví dụ đa dạng | Đạt. A1 là case bình thường, A5 thiếu thông tin, A2 và A3 giống nhau nhưng khác nhãn |
| Ví dụ không lấy từ dữ liệu test | Đạt |
| Cùng dữ liệu, cùng model, chỉ sửa theo lỗi trên dev | Đạt |
| Ít nhất 90% dòng JSON hợp lệ | Đạt, v3 100% |
| Bản có ví dụ đúng nhiều hơn trên holdout | Đạt, 60/60 so với 43/60 |
| Bản cuối cho cùng một nhãn ở 3 lần chạy holdout | Đạt trên holdout, 20/20. **Chưa đạt trên holdout 2**, 19/20 |
| Holdout không đổi giữa các phiên bản | Đạt |

## Hạn chế
- **v3 chưa ổn định hẳn** ở nhóm dùng phòng xong sớm. Em đã thử sửa ví dụ A4 thêm một lần nhưng K10 vẫn sai và điểm dev kém hơn, nên giữ v3. Thử v3 trên 20 case khác cũng gặp lại lỗi này, đúng 57/60.
- **Điểm trên holdout có thể cao hơn thực tế.** Lần sửa cuối của v3 diễn ra sau khi holdout đã chạy, bản v3 trước đó đúng 59/60. Trên holdout 2, mức hơn v1 nhỏ hơn nhiều.
- **Số case còn ít.** 60 lượt chấm chỉ là 20 case lặp lại 3 lần, nên chênh 2 đến 3 lượt có thể do ngẫu nhiên. Các tập đều do người viết prompt soạn.
- **Chạy qua Claude Code, không gọi API trực tiếp.** `run.py` đã tắt tool, skill và thay system prompt mặc định, nhưng kết quả vẫn có thể khác khi gọi API.
- **Kết quả này chỉ tính cho Claude Haiku.** Thử v1 trên Gemini thì được 38/40 dev và 19/20 holdout, nên với model đó ví dụ có thể không giúp thêm nhiều.
