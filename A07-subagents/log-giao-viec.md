# Log giao việc Subagents · Sự cố BookRoom v2.4.1

- **Trạng thái:** `done`
- **Số lượt agent chính:** `4`
- **Token agent chính:** input `7177` / output `917`
- **Tổng token các subagent (ngữ cảnh riêng):** input `11679` / output `1288`
- **Dữ liệu tool thô bên trong subagent:** `8175` ký tự → **tóm tắt trả về agent chính:** `2554` ký tự (giảm **68.8%**)

## Nhiệm vụ giao cho agent chính
> Hệ thống BookRoom sau khi deploy bản 2.4.1 gặp lỗi 503 ở API và job đặt phòng bị dead-letter. Hãy điều tra hai file log độc lập trong `logs/` (`api-gateway.log` và `booking-worker.log`), sau đó đối chiếu nguyên nhân với `config.yaml` và `CHANGELOG.md` trong `repo/`. Tự kiểm chứng các dòng bằng chứng quan trọng nhất trước khi kết luận.

## Chi tiết các lần giao việc

### Đợt 1 (lượt 1) · chế độ `parallel` · thời gian `11921 ms`

#### Task `inv_api` → subagent `log-investigator` (depth `1`)
- **Tool được phép:** `search_log, read_log_range`
- **Cô lập ngữ cảnh:** `True`
- **Brief:** Điều tra lỗi 503 trong logs/api-gateway.log
- **Token subagent:** input `4736` / output `426` | tool thô `3566` ký tự → tóm tắt `788` ký tự
- **Tool calls bên trong subagent (2):**
  - Lượt 1: `search_log({"file": "api-gateway.log", "max_hits": 40, "pattern": "503|ERROR|WARN"})` → `834` ký tự, error=`False`
  - Lượt 2: `read_log_range({"end_line": 640, "file": "api-gateway.log", "start_line": 615})` → `2732` ký tự, error=`False`
- **Kiểm schema:** `ĐẠT`
- **Kiểm chứng trích dẫn bằng code:** `ĐẠT`
  - ✓ `logs/api-gateway.log:625` — khớp nguyên văn
  - ✓ `logs/api-gateway.log:628` — khớp nguyên văn
- **Kết quả rút gọn trả về agent chính:**
```json
{
  "log_file": "api-gateway.log",
  "severity": "high",
  "error_signature": "status=503 reason=db_pool_exhausted pool=20/20",
  "first_seen": "2026-12-29T08:31:24.369Z",
  "root_cause": "Lỗi 503 xảy ra do cạn kiệt kết nối cơ sở dữ liệu (db_pool_exhausted) khi background job expiry-sweeper chiếm giữ các connection quá lâu (held_ms cao).",
  "evidence": [
    {
      "line": 625,
      "excerpt": "2026-12-29T08:31:15.015Z WARN  db-pool active=20/20 waiting=11 job=expiry-sweeper held_ms=9400"
    },
    {
      "line": 628,
      "excerpt": "2026-12-29T08:31:24.369Z ERROR req=req-10628 route=POST /api/bookings status=503 reason=db_pool_exhausted wait_ms=5002 pool=20/20"
    }
  ],
  "confidence": "high",
  "recommended_check": "Kiểm tra cấu hình kích thước connection pool (db-pool) hoặc tối ưu hóa truy vấn của background job expiry-sweeper."
}
```

#### Task `inv_worker` → subagent `log-investigator` (depth `1`)
- **Tool được phép:** `search_log, read_log_range`
- **Cô lập ngữ cảnh:** `True`
- **Brief:** Điều tra lỗi job dead-letter trong logs/booking-worker.log
- **Token subagent:** input `4624` / output `550` | tool thô `3791` ký tự → tóm tắt `1167` ký tự
- **Tool calls bên trong subagent (2):**
  - Lượt 1: `search_log({"file": "booking-worker.log", "max_hits": 30, "pattern": "ERROR|WARN|dead-letter|FAIL|Exception"})` → `791` ký tự, error=`False`
  - Lượt 2: `read_log_range({"end_line": 760, "file": "booking-worker.log", "start_line": 735})` → `3000` ký tự, error=`False`
- **Kiểm schema:** `ĐẠT`
- **Kiểm chứng trích dẫn bằng code:** `ĐẠT`
  - ✓ `logs/booking-worker.log:742` — khớp nguyên văn
  - ✓ `logs/booking-worker.log:748` — khớp nguyên văn
  - ✓ `logs/booking-worker.log:751` — khớp nguyên văn
- **Kết quả rút gọn trả về agent chính:**
```json
{
  "log_file": "booking-worker.log",
  "severity": "high",
  "error_signature": "duplicate_booking_on_retry_without_idempotency_key",
  "first_seen": "2026-12-29T08:37:06.159Z",
  "root_cause": "Booking BK-8841 gặp lỗi timeout DB ở lần thử đầu tiên và tiến hành retry mà không có idempotency key, dẫn đến vi phạm unique constraint (uq_room_slot_active) do bản ghi đã được tạo hoặc đang xử lý, cuối cùng bị chuyển vào dead-letter queue.",
  "evidence": [
    {
      "line": 742,
      "excerpt": "2026-12-29T08:37:06.159Z WARN  job=job-20742 task=confirm_booking booking_id=BK-8841 attempt=1/3 error=timeout_waiting_db idempotency_key=NONE"
    },
    {
      "line": 748,
      "excerpt": "2026-12-29T08:37:24.192Z ERROR job=job-20748 task=confirm_booking booking_id=BK-8841 attempt=2/3 error=duplicate_key constraint=uq_room_slot_active room=R-204"
    },
    {
      "line": 751,
      "excerpt": "2026-12-29T08:37:33.769Z ERROR job=job-20751 task=confirm_booking booking_id=BK-8841 attempt=3/3 status=dead_letter reason=duplicate_booking_on_retry_without_idempotency_key"
    }
  ],
  "confidence": "high",
  "recommended_check": "Kiểm tra cơ chế sinh và truyền idempotency_key từ client hoặc worker trong các request retry khi gặp lỗi timeout DB."
}
```

### Đợt 2 (lượt 2) · chế độ `sequential` · thời gian `42063 ms`

#### Task `audit_config` → subagent `config-auditor` (depth `1`)
- **Tool được phép:** `read_doc`
- **Cô lập ngữ cảnh:** `True`
- **Brief:** Đối chiếu cấu hình trong repo/config.yaml và thay đổi trong repo/CHANGELOG.md liên quan đến việc giảm max_connections của db pool hoặc cập nhật timeout/idempotency trong bản 2.4.1.
- **Token subagent:** input `2319` / output `312` | tool thô `818` ký tự → tóm tắt `599` ký tự
- **Tool calls bên trong subagent (3):**
  - Lượt 1: `read_doc({"file": "repo/config.yaml"})` → `73` ký tự, error=`True`
  - Lượt 2: `read_doc({"file": "config.yaml"})` → `352` ký tự, error=`False`
  - Lượt 3: `read_doc({"file": "CHANGELOG.md"})` → `393` ký tự, error=`False`
- **Kiểm schema:** `ĐẠT`
- **Kiểm chứng trích dẫn bằng code:** `ĐẠT`
  - ✓ `repo/config.yaml:4` — khớp nguyên văn
  - ✓ `repo/CHANGELOG.md:4` — khớp nguyên văn
- **Kết quả rút gọn trả về agent chính:**
```json
{
  "version": "2.4.1",
  "matches_log_symptom": true,
  "relevant_findings": [
    {
      "file": "config.yaml",
      "line": 4,
      "excerpt": "  db_pool_max: 20",
      "note": "Cấu hình db_pool_max là 20 kết nối cho phiên bản 2.4.1."
    },
    {
      "file": "CHANGELOG.md",
      "line": 4,
      "excerpt": "- Thêm job `expiry-sweeper` chạy mỗi 10 giây, dùng chung `db_pool_max` (20 kết nối) với API chính và giữ kết nối trong lúc quét.",
      "note": "Changelog ghi nhận expiry-sweeper dùng chung 20 kết nối pool."
    }
  ],
  "conclusion": "Cấu hình db pool và idempotency trong config.yaml khớp hoàn toàn với các ghi nhận tại phiên bản 2.4.1 trong CHANGELOG.md."
}
```

## Agent chính tự kiểm chứng dòng bằng chứng (`verify_line`)
- ✓ Lượt 3: `logs/api-gateway.log:628` → `logs/api-gateway.log:628: 2026-12-29T08:31:24.369Z ERROR req=req-10628 route=POST /api/bookings status=503 reason=db_pool_exhausted wait_ms=5002 pool=20/20`
- ✓ Lượt 3: `logs/booking-worker.log:748` → `logs/booking-worker.log:748: 2026-12-29T08:37:24.192Z ERROR job=job-20748 task=confirm_booking booking_id=BK-8841 attempt=2/3 error=duplicate_key constraint=uq_room_slot_active room=R-204`
- ✓ Lượt 3: `repo/config.yaml:4` → `repo/config.yaml:4:   db_pool_max: 20`

## Kết luận cuối của agent chính
### Báo cáo điều tra sự cố BookRoom (Bản 2.4.1)

#### 1. Nguyên nhân gốc của lỗi 503 ở API
* **Mô tả:** API trả về mã lỗi `503 Service Unavailable` do cạn kiệt kết nối (`db_pool_exhausted`, pool đạt mức `20/20`).
* **Nguyên nhân cốt lõi:** Theo `CHANGELOG.md` và `config.yaml`, bản 2.4.1 đã bổ sung background job `expiry-sweeper` dùng chung connection pool với API chính (`db_pool_max: 20`). Job này giữ kết nối quá lâu (`held_ms=9400`), làm toàn bộ connection trong pool bị chiếm dụng và gây nghẽn các request đến `POST /api/bookings`.
* **Bằng chứng đã xác minh (`logs/api-gateway.log`, dòng 628):**
  ```text
  2026-12-29T08:31:24.369Z ERROR req=req-10628 route=POST /api/bookings status=503 reason=db_pool_exhausted wait_ms=5002 pool=20/20
  ```

#### 2. Nguyên nhân gốc của job đặt phòng bị đưa vào Dead-Letter Queue
* **Mô tả:** Job `confirm_booking` (Booking `BK-8841`) thất bại sau các lần thử và bị đẩy vào dead-letter queue.
* **Nguyên nhân cốt lõi:** Ở lần thử đầu tiên, job gặp lỗi `timeout_waiting_db` và thực hiện retry mà không có `idempotency_key`. Do bản ghi trước đó thực tế đã được ghi nhận hoặc đang xử lý ở dưới DB, lần retry tiếp theo vi phạm ràng buộc độc nhất (`uq_room_slot_active`), dẫn đến lỗi `duplicate_key` và chuyển sang dead-letter queue.
* **Bằng chứng đã xác minh (`logs/booking-worker.log`, dòng 748):**
  ```text
  2026-12-29T08:37:24.192Z ERROR job=job-20748 task=confirm_booking booking_id=BK-8841 attempt=2/3 error=duplicate_key constraint=uq_room_slot_active room=R-204
  ```

#### 3. Đối chiếu Cấu hình & Changelog (`repo/config.yaml`, dòng 4)
* Cấu hình giới hạn kết nối DB:
  ```yaml
  db_pool_max: 20
  ```
* Dung lượng pool `20` kết nối là quá nhỏ khi gộp chung hoạt động quét hết hạn của `expiry-sweeper` và lưu lượng API cao, dẫn đến tình trạng cạn kiệt tài nguyên.
