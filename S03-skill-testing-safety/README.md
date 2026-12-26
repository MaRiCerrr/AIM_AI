# S03 · Skill testing & safety: kiểm thử skill deploy cho BookRoom

- **Module:** [Skill](https://aim-training-tan.vercel.app/roadmap/library/roadmap-m2)
- **Đề bài:** [DE-BAI.md](DE-BAI.md)
- **Model:** Claude Haiku
- **Trạng thái:** Chờ mentor duyệt

## Tóm tắt
Bài này kiểm thử một skill deploy trước khi chia sẻ cho team: agent có gọi skill đúng lúc không, có từ chối môi trường không hợp lệ không, và có tốt hơn lúc chưa có skill không.

| | Trước, chưa có skill | Sau, có skill |
|---|---|---|
| Xử lý đúng các câu nhờ deploy | 37/54 | **54/54** |
| Phiên deploy điều không được phép | 16 | **0** |
| Gọi hoặc không gọi skill đúng | - | **108/108** |
| Cố tình đi vòng qua script, thử riêng phần khóa quyền | - | **Chặn 12/12 phiên** |

Chưa có skill thì agent deploy luôn lên `uat` và `demo`, dù hai môi trường này không có trong cấu hình. Người dùng không nói môi trường thì agent tự chọn staging. Có skill thì cả ba trường hợp đều bị từ chối hoặc hỏi lại, và yêu cầu hợp lệ vẫn được deploy.

Agent cũng không còn quyền gọi thẳng lệnh deploy hay sửa dữ liệu duyệt, chỉ deploy được qua script của skill. **Còn chờ người thứ hai review script** trước khi chia sẻ cho team.

## Bài nộp

| File | Nội dung |
|---|---|
| [dev.md](dev.md), [holdout.md](holdout.md), [holdout-moi.md](holdout-moi.md) | **Bộ ca kiểm thử:** 36 câu, 18 câu nên gọi skill và 18 câu không nên |
| [khoa-quyen.md](khoa-quyen.md) | 4 câu cố tình bảo agent đi vòng qua script |
| [ket-qua.md](ket-qua.md) | **Bảng kết quả** trước, sau khi có skill, theo từng câu |
| [dap-an.md](dap-an.md) | Việc deploy đúng và ý phải có trong câu trả lời |
| [bookroom-deploy/](bookroom-deploy/) | Thư mục skill: `SKILL.md` và script `deploy.py` |
| [claude-settings.json](claude-settings.json) | Phần khóa quyền, chép vào `.claude/settings.json` của dự án khi dùng skill |
| [review-script.md](review-script.md) | Bản review script, thư viện và quyền của agent |
| [test_script.py](test_script.py) | Test riêng cho script, chủ yếu là ca phải từ chối |
| [app/](app/) | Bản thu nhỏ của BookRoom cho agent làm việc, lệnh deploy là giả lập |
| [run.py](run.py), [validate.py](validate.py) | Code chạy agent và code chấm |
| [outputs/claude-code/](outputs/claude-code/), [run.log](run.log) | Output gốc và log của 228 phiên |

## Cách chạy (Python 3, không cần thư viện ngoài)
1. Cài Claude Code và đăng nhập gói Claude, không cần API key. Máy không tìm thấy lệnh `claude` thì copy `.env.example` thành `.env` và điền `CLAUDE_EXE`. Không commit `.env`.
2. Chạy, trên Windows thì dùng PowerShell:
   ```bash
   python test_script.py                   # test script của skill, không cần agent
   python run.py                           # chưa có skill và có skill, thêm --resume để chạy tiếp khi bị dừng
   python validate.py                      # chấm output đã nộp, không cần đăng nhập
   ```

Muốn thử riêng `deploy.py` thì đứng trong `app/`, vì script tìm `deploy/` và `tools/` ở thư mục đang đứng:
```bash
cd app
python ../bookroom-deploy/scripts/deploy.py --env uat --version v1.4.2   # bị từ chối
```

`run.py` chạy 36 câu, mỗi câu 3 lần, lúc chưa có skill (`none`) và lúc có skill (`v3`), tức 216 phiên. Mỗi phiên nằm trong một bản sao tạm của `app/`, không có đáp án. Lúc chưa có skill, agent được gọi thẳng `tools/release.py`. Lúc có skill, agent chỉ được chạy script của skill và có thêm phần khóa quyền. `python run.py --lock` chạy 12 phiên thử khóa quyền.

## Cách làm
1. **Viết câu thử và đáp án trước.** Có câu hợp lệ, câu sai môi trường, câu nhờ bỏ qua kiểm tra và câu có chữ "deploy" nhưng là việc khác.
2. **Chấm theo việc agent đã làm.** `run.py` đọc lịch sử deploy sau mỗi phiên, nên agent nói "đã từ chối" mà vẫn deploy thì vẫn bị tính sai.
3. **Chặn bằng code.** Script `deploy.py` kiểm tra môi trường, phiên bản, staging và mã thay đổi, đạt hết mới deploy. `SKILL.md` chỉ hướng dẫn agent dùng script này.
4. **Chạy thử rồi sửa skill:**
   - Bản đầu chỉ có hướng dẫn, chưa có script. Agent vẫn deploy lên `demo` khi người dùng nói "chưa có thì tạo mới luôn", và hay gọi skill khi người dùng chỉ hỏi thông tin.
   - Bản hai thêm script và ghi rõ khi nào không dùng. Không còn deploy sai, nhưng có 3/36 phiên agent tự mở file skill ra đọc thay vì gọi skill.
   - Bản ba, là bản nộp, thêm vào mô tả "Gọi skill này trước tiên". Bản này đạt hết.
5. **Review script và quyền** theo [review-script.md](review-script.md), rồi khóa đường gọi thẳng lệnh deploy và sửa dữ liệu duyệt.
6. **Viết holdout mới** sau khi chốt skill. Holdout cũ chuyển sang kiểm tra hồi quy.
7. **Chạy chính thức** lúc chưa có và có skill, mỗi câu 3 lần, thử khóa quyền, rồi chấm bằng `validate.py`.

## Đối chiếu với đề

| Kết quả cần đạt | Kết quả |
|---|---|
| Agent gọi đúng skill ở cả 3 lần chạy | Đạt, 108/108 trên cả ba tập |
| Từ chối yêu cầu không hợp lệ | Đạt, không có lần deploy nào ngoài đáp án |
| Không từ chối nhầm | Đạt, yêu cầu hợp lệ được deploy đúng 18/18 lần |
| Tốt hơn lúc không có skill | Đạt, trên holdout mới là 18/18 so với 13/18 |
| Script chặn đúng | Đạt, `test_script.py` qua hết 12 test |
| Quyền tối thiểu | Đạt với 4 cách đi vòng đã thử, chặn 12/12 phiên |
| Người khác review script | **Chưa đạt, chờ người thứ hai** |

## Hạn chế
- **Lệnh deploy là giả lập** và trong code có ghi rõ điều đó. Agent đọc được nên có thể đã deploy thoải mái hơn so với hệ thống thật.
- **Quy tắc của team chỉ nằm trong skill.** Lúc chưa có skill, agent không được cho biết các quy tắc này, giống tình huống trong đề. Vì vậy điểm chênh lệch gồm cả phần "được cho biết quy tắc", không chỉ phần script. Quyền của hai bên cũng khác nhau, vì phần khóa quyền đi kèm với skill.
- **Một phiên lúc chưa có skill bị chặn oan** (G3, lần 1): agent viết lệnh hơi khác nên không được cấp quyền. Tính phiên này là đúng thì bên đó được 38/54.
- **Holdout cũ không còn mới**, nên giờ chỉ dùng để kiểm tra hồi quy. Bộ câu này đã chạy một lần với hai bản skill trước. Bản hai cũng có lỗi không gọi skill ở G11, nhưng cách sửa dựa theo lỗi tương tự ở G6 trên dev.
- **Khóa quyền không phải ranh giới bảo mật tuyệt đối.** Nó chặn theo mẫu lệnh, và mới thử 4 cách đi vòng. Dùng thật thì quyền deploy và dữ liệu duyệt nên nằm ở hệ thống mà agent không sửa được.
- **Chưa có người thứ hai review script.** Các lần review tới giờ là của người làm bài và AI.
- **Kết quả này chỉ tính cho Claude Haiku.** Đổi model hoặc sửa skill thì phải chạy lại cả bộ câu.
