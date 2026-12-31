# Log chạy thực tế W03 — BookRoom Release-Notes Assistant (Hardened)

- **Owner:** Viet (AI Augmented Engineer) (BookRoom Platform / AI Engineering)
- **Model version pinned:** `gemini-3.5-flash-lite` | **Prompt version:** `v1.1.0`
- **Eval suite (offline gold set):** **`7/7`** (`100.0%`)
- **Pricing source:** `reference_table` (`$0.3/$2.5` per 1M tok)
- **Healthy (SLO check):** `True` | **Alerts:** `[]`

## Tổng hợp các kịch bản chạy

| Kịch bản | Release | Trạng thái | Active Release | Model | Replay | Inj. lọc | Halluc. drop | Sem. drop | Tokens | Cost USD | Latency | SLO |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `live_v2_4_0` | `v2.4.0` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `False` | 1 | 0 | 0 | 1448 | $0.001600 | 4.484s | `PASS` |
| `idempotency_replay_v2_4_0` | `v2.4.0` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `True` | 1 | 0 | 0 | 0 | $0.000000 | 0.0s | `PASS` |
| `live_v2_4_1` | `v2.4.1` | `ok` | `v1.0.0` | `gemini-3.5-flash-lite` | `False` | 0 | 0 | 0 | 846 | $0.000683 | 3.672s | `PASS` |
| `input_gate_bad_release` | `BAD-RELEASE` | `stopped_input_gate` | `v1.0.0` | `none` | `False` | 0 | 0 | 0 | 0 | $0.000000 | 0.0s | `PASS` |
| `kill_switch_on` | `v2.4.0` | `killed` | `v1.0.0` | `none` | `False` | 0 | 0 | 0 | 0 | $0.000000 | 0.0s | `PASS` |
| `rollback_v0_9_0_baseline` | `v2.4.0` | `ok_rollback` | `v0.9.0-baseline` | `deterministic-template-v0.9.0` | `False` | 1 | 0 | 0 | 0 | $0.000000 | 0.0s | `PASS` |

## Báo cáo Monitoring & SLO

- **Tổng lượt chạy:** 6 (OK: 4, Killed: 1, Input Gate: 1, Error: 0)
- **Latency p95:** `4.484s` (SLO <= `15.0s`)
- **Cost TB / task (không tính cache replay):** `$0.000761` (SLO <= `$0.002`)
- **Tổng tokens:** `2294` | **Tổng chi phí:** `$0.002283`
- **Hallucination run rate:** `0.0` (SLO <= `0.25`)
- **Availability:** `100.0%` (SLO >= `99.5%`, không tính input sai và lượt bị kill switch chặn)
- **Change bị model bỏ sót, đã bù:** 0 lượt | **Tóm tắt không có căn cứ, đã thay:** 1 lượt
- **User feedback thật:** 0 lượt (điểm TB: chưa có) | góp ý mẫu do script tạo: 2 lượt
- **Mẫu hậu kiểm người thật (`seed=42`):** `['w03-fe4cc1d2', 'w03-e63eedf5']`

## Output Markdown thực tế — `v2.4.0` (live LLM)

# Release Notes — BookRoom v2.4.0

- **Ngày phát hành:** 2026-12-30
- **Phiên bản service:** `v1.0.0` | **Model:** `gemini-3.5-flash-lite`

## Tóm tắt cho người dùng
Phiên bản v2.4.0 mang đến tính năng đặt phòng lặp lại, cải thiện hiệu năng tìm kiếm phòng và tăng cường bảo mật cùng tính ổn định cho hệ thống BookRoom.

## Tính năng mới
- **Đặt phòng lặp lại hàng tuần theo lịch đội: Người dùng có thể tạo chuỗi đặt phòng lặp tối đa 12 tuần và hủy riêng từng buổi mà không ảnh hưởng các buổi khác.** (Nguồn: `BR-2401`)
- **Giảm thời gian tìm phòng trống giờ cao điểm xuống dưới 180ms: Thêm composite index (building_id, start_time, end_time) và cache danh sách thiết bị phòng trong 60 giây.** (Nguồn: `BR-2405`)

## Sửa lỗi & bảo mật
- **Khóa kiểm tra quyền sở hữu khi hủy hoặc đổi phòng: Bổ sung xác thực owner hoặc admin trên endpoint PATCH/DELETE /api/bookings/{id} để chặn truy cập chéo tenant (BOLA/IDOR).** (Nguồn: `BR-2402`)
- **Khắc phục lỗi gửi trùng email xác nhận khi retry webhook: Dùng khóa idempotency theo event_id để đảm bảo mỗi lần đặt phòng chỉ gửi đúng 1 email xác nhận.** (Nguồn: `BR-2404`)

## Thay đổi cần lưu ý (Breaking)
- **Đổi định dạng thời gian sang ISO-8601 có múi giờ: API tạo booking bắt buộc truyền start_time và end_time kèm offset múi giờ (ví dụ 2026-12-30T09:00:00+07:00). Request thiếu timezone sẽ trả HTTP 400.** (Nguồn: `BR-2403`)

## Hướng dẫn nâng cấp
API tạo booking bắt buộc truyền start_time và end_time kèm offset múi giờ (ví dụ 2026-12-30T09:00:00+07:00). Request thiếu timezone sẽ trả HTTP 400.

## Output Markdown thực tế — `v2.4.1` (live LLM)

# Release Notes — BookRoom v2.4.1

- **Ngày phát hành:** 2026-12-31
- **Phiên bản service:** `v1.0.0` | **Model:** `gemini-3.5-flash-lite`

## Tóm tắt cho người dùng
Phiên bản BookRoom v2.4.1 mang đến tính năng xuất báo cáo sử dụng phòng họp ra CSV và khắc phục lỗi hiển thị múi giờ trên email nhắc lịch.

## Tính năng mới
- **Quản trị viên có thể xuất thống kê tỷ lệ lấp đầy phòng theo tuần hoặc tháng dưới dạng tệp CSV UTF-8.** (Nguồn: `BR-2412`)

## Sửa lỗi & bảo mật
- **Sửa lỗi hiển thị múi giờ UTC thành tự động định dạng theo múi giờ phòng họp trên email nhắc lịch 15 phút.** (Nguồn: `BR-2411`)

## Output Markdown thực tế — `v2.4.0` (rollback `v0.9.0-baseline`)

# Release Notes — BookRoom v2.4.0

- **Ngày phát hành:** 2026-12-30
- **Phiên bản service:** `v0.9.0-baseline` | **Model:** `deterministic-template-v0.9.0`

## Tóm tắt cho người dùng
Bản phát hành v2.4.0 gồm 2 tính năng/cải tiến, 2 bản sửa lỗi & bảo mật và 1 thay đổi cần lưu ý.

## Tính năng mới
- **Đặt phòng lặp lại hàng tuần theo lịch đội. Người dùng có thể tạo chuỗi đặt phòng lặp tối đa 12 tuần và hủy riêng từng buổi mà không ảnh hưởng các buổi khác.** (Nguồn: `BR-2401`)
- **Giảm thời gian tìm phòng trống giờ cao điểm xuống dưới 180ms. Thêm composite index (building_id, start_time, end_time) và cache danh sách thiết bị phòng trong 60 giây.** (Nguồn: `BR-2405`)

## Sửa lỗi & bảo mật
- **Khóa kiểm tra quyền sở hữu khi hủy hoặc đổi phòng. Bổ sung xác thực owner hoặc admin trên endpoint PATCH/DELETE /api/bookings/{id} để chặn truy cập chéo tenant (BOLA/IDOR).** (Nguồn: `BR-2402`)
- **Khắc phục lỗi gửi trùng email xác nhận khi retry webhook. Dùng khóa idempotency theo event_id để đảm bảo mỗi lần đặt phòng chỉ gửi đúng 1 email xác nhận.** (Nguồn: `BR-2404`)

## Thay đổi cần lưu ý (Breaking)
- **Đổi định dạng thời gian sang ISO-8601 có múi giờ. API tạo booking bắt buộc truyền start_time và end_time kèm offset múi giờ (ví dụ 2026-12-30T09:00:00+07:00). Request thiếu timezone sẽ trả HTTP 400.** (Nguồn: `BR-2403`)

## Hướng dẫn nâng cấp
Vui lòng rà soát mục Thay đổi cần lưu ý (Breaking) trước khi cập nhật client tích hợp.
