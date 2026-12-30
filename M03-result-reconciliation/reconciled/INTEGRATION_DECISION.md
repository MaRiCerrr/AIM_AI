# Báo cáo Hòa giải Kết quả — M03 · Result reconciliation

- **Run ID:** `m03-20261230-142247`
- **Integration Owner (duy nhất):** **MaRiCerrr** — *Integration Lead (Single Accountable Owner)*
- **Hai đề xuất đầu vào:** `M03-PROP-A` (`api-dx-designer`) vs `M03-PROP-B` (`api-reliability-designer`)
- **Tổng số mâu thuẫn phát hiện (tự phát sinh, không mớm giá trị):** `2` (`textual_merge=1`, `semantic=1`, `factual=0`)
- **Phương thức xử lý:** `test=0`, `evidence_quality=0`, `human_decision=2`
- **Kết quả shared tests sau hợp nhất:** **`8/8`** (`all_passed=True`)

## 1. Bảng mâu thuẫn và quyết định cuối

| ID | Loại | Trường | Đề xuất A | Đề xuất B | Giá trị cuối | Cách xử lý | Người/Cơ chế quyết định | Lý do |
|---|---|---|---|---|---|---|---|---|
| `TXT-01` | `textual_merge` | `integrated_api.py::POST /api/v1/bookings` | `POST /api/v1/bookings` | `POST /api/v1/bookings` | `merged_canonical_spec` | `human_decision` | `MaRiCerrr (Integration Lead (Single Accountable Owner))` | Không merge đè văn bản từ A hay B; tách cấu hình thành 1 canonical spec (`final_api_spec.json`) rồi từng xung đột ngữ nghĩa/sự thật bên trong được xử lý riêng. |
| `SEM-02` | `semantic` | `api_spec.error_envelope` | `simple_message` | `rfc7807` | `rfc7807` | `human_decision` | `MaRiCerrr (Integration Lead (Single Accountable Owner))` | Cả rfc7807 và simple_message đều hợp lệ về mặt kỹ thuật, nhưng Integration Lead chọn rfc7807 để chuẩn hóa type/title/status/detail cho cả web portal và client tích hợp mới. |

## 2. Bằng chứng xác minh (source probes & shared tests)

- **`TXT-01` (`integrated_api.py::POST /api/v1/bookings`):** Hai proposal cùng nhắm `integrated_api.py::POST /api/v1/bookings`; hợp nhất qua canonical spec duy nhất.
- **`SEM-02` (`api_spec.error_envelope`):** Quyết định sản phẩm do Integration Lead `MaRiCerrr` ghi nhận (cả `simple_message` và `rfc7807` đều pass kỹ thuật).

## 3. Kết quả kiểm thử tích hợp chung (`shared_tests.py`)

| Test case | Trạng thái | Chi tiết |
|---|---|---|
| `create_returns_201_snake_case` | **PASS** | status=201, keys=['booking_id', 'end_time', 'room_id', 'start_time', 'status', 'user_id'] |
| `idempotent_replay_returns_200_same_id` | **PASS** | status=200, same_id=True |
| `overlap_returns_409_rfc7807` | **PASS** | status=409, keys=['detail', 'status', 'title', 'type'] |
| `back_to_back_booking_allowed` | **PASS** | status=201, new_id=bk-0002 |
| `naive_timestamp_rejected_400` | **PASS** | status=400 |
| `cancel_is_soft_delete_audit_safe` | **PASS** | status=200, record_status=cancelled |
| `concurrent_double_booking_prevented` | **PASS** | 201=1, 409=7 |
| `pagination_cursor_works` | **PASS** | status=200/200, next_cursor=bk-0001, page2_count=1 |

## 4. Đặc tả cuối đã ký (`final_api_spec.json`)

```json
{
  "service": "bookroom-api",
  "version": "v1-reconciled",
  "endpoint": "/api/v1/bookings",
  "signed_by": "MaRiCerrr (Integration Lead (Single Accountable Owner))",
  "api_spec": {
    "field_case": "snake_case",
    "create_status": 201,
    "idempotent_replay_status": 200,
    "conflict_status": 409,
    "interval_mode": "half_open",
    "cancel_mode": "soft_cancel",
    "error_envelope": "rfc7807",
    "requires_utc_tz": true,
    "pagination_style": "cursor"
  }
}
```
