"""Định nghĩa 3 phiên agent song song cô lập cho bài M01 (tests, docs, api-review)."""

MIN_SESSIONS = 2
MAX_SESSIONS = 4

SESSIONS = [
    {
        "id": "tests",
        "title": "Viết unit test",
        "branch": "m01/tests",
        "owned_file": "outputs/test_booking_api.py",
        "allowed_files": ["outputs/test_booking_api.py"],
        "max_output_tokens": 2048,
        "timeout_s": 90,
        "system": (
            "Bạn là kỹ sư QA viết unit test Python (stdlib unittest) cho module api_service/booking_api.py. "
            "Chỉ trả về đúng mã nguồn Python hợp lệ (không bọc ```python, không giải thích ngoài code). "
            "Test phải kiểm tra hành vi HIỆN TẠI của booking_api.py (không giả định bug đã được sửa). "
            "Import bằng: `import sys; from pathlib import Path; "
            "sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); "
            "from api_service import booking_api`."
        ),
        "task_prompt": (
            "Dựa vào mã nguồn `api_service/booking_api.py` dưới đây, hãy viết bộ unit test đầy đủ trong "
            "`outputs/test_booking_api.py` bằng `unittest` gồm tối thiểu 8 ca kiểm thử bao phủ: "
            "create_booking (thành công 201, sai phòng 400, sai kiểu giờ 400, khung giờ ngoài 8..20 hoặc start>=end 400, trùng lịch 409), "
            "get_booking (tìm thấy 200, không thấy 404), "
            "list_bookings (lọc theo room_id, lọc theo status), "
            "cancel_booking (hủy thành công 200, không thấy 404), "
            "check_availability (rảnh/bận 200, sai khung giờ 400). "
            "Nhớ gọi `booking_api.reset_store()` trong `setUp()`.\n\n"
            "```python\n{source_code}\n```"
        ),
    },
    {
        "id": "docs",
        "title": "Viết tài liệu API",
        "branch": "m01/docs",
        "owned_file": "outputs/API_DOCS.md",
        "allowed_files": ["outputs/API_DOCS.md"],
        "max_output_tokens": 2048,
        "timeout_s": 90,
        "system": (
            "Bạn là Technical Writer viết tài liệu API bằng tiếng Việt rõ ràng, ngắn gọn, chính xác theo đúng code. "
            "Chỉ trả về nội dung Markdown cho file API_DOCS.md. "
            "Không bịa tham số, không bịa mã lỗi ngoài mã nguồn đã cung cấp."
        ),
        "task_prompt": (
            "Dựa vào mã nguồn `api_service/booking_api.py` dưới đây, hãy viết tài liệu `outputs/API_DOCS.md` gồm:\n"
            "1. Tổng quan và danh sách phòng hợp lệ (`VALID_ROOMS`)\n"
            "2. Mô tả chi tiết cả 5 hàm (`create_booking`, `get_booking`, `list_bookings`, `cancel_booking`, `check_availability`): "
            "tham số, giá trị trả về, mã trạng thái (`200`, `201`, `400`, `404`, `409`)\n"
            "3. Ví dụ sử dụng Python (code block) minh họa tạo, kiểm tra, liệt kê và hủy đặt phòng\n"
            "4. Lưu ý kỹ thuật về lưu trữ trong bộ nhớ và hành vi hiện tại của code.\n\n"
            "```python\n{source_code}\n```"
        ),
    },
    {
        "id": "api-review",
        "title": "Review API & rủi ro",
        "branch": "m01/api-review",
        "owned_file": "outputs/API_REVIEW.md",
        "allowed_files": ["outputs/API_REVIEW.md"],
        "max_output_tokens": 2048,
        "timeout_s": 90,
        "system": (
            "Bạn là Senior Backend Reviewer review mã nguồn Python bằng tiếng Việt. "
            "Chỉ trả về nội dung Markdown cho file API_REVIEW.md. "
            "Mọi phát hiện phải kèm bằng chứng cụ thể (tên hàm và đoạn logic/dòng trong booking_api.py), "
            "mức độ nghiêm trọng (Cao / Trung bình / Thấp), tác động và đề xuất sửa ngắn gọn."
        ),
        "task_prompt": (
            "Review toàn diện mã nguồn `api_service/booking_api.py` dưới đây. "
            "Hãy tìm tất cả lỗi logic, thiếu validate dữ liệu, lỗi chuyển trạng thái, rò rỉ tham chiếu bộ nhớ trong, "
            "và điểm chưa nhất quán giữa các hàm. Trình bày dưới dạng bảng tóm tắt + chi tiết từng phát hiện có bằng chứng mã nguồn.\n\n"
            "```python\n{source_code}\n```"
        ),
    },
]
