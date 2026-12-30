"""Bộ chấm xác định (deterministic graders) cho đầu ra 3 phiên M01."""
import re
import subprocess
import sys
from pathlib import Path

REQUIRED_FUNCTIONS = (
    "create_booking",
    "get_booking",
    "list_bookings",
    "cancel_booking",
    "check_availability",
)

REQUIRED_STATUS_CODES = ("200", "201", "400", "404", "409")

REVIEW_PATTERNS = {
    "boundary_overlap": r"(_has_conflict.{0,120}(<=|>=|nối tiếp|liền kề|biên|back-to-back)|nối tiếp|liền kề|back-to-back|chồng lấn biên)",
    "missing_validation": r"(title|organizer|attendees).{0,80}(rỗng|âm|validate|kiểm tra|trống|không hợp lệ|invalid)",
    "cancel_transition": r"(cancel_booking|đã hủy|cancelled).{0,100}(hủy lại|ghi đè|409|trạng thái|idempoten)",
    "mutable_reference": r"(copy|tham chiếu|mutate|biến đổi|dict gốc|trả về trực tiếp|internal)",
    "room_validation_inconsistency": r"(check_availability).{0,120}(VALID_ROOMS|phòng không hợp lệ|không kiểm tra phòng)",
}


def strip_code_fence(text):
    stripped = text.strip()
    match = re.match(r"^```(?:python|py|markdown|md)?\s*\n(.*?)\n```$", stripped, flags=re.DOTALL)
    return match.group(1).strip() if match else stripped


def grade_tests(test_file_path, cwd=None, timeout=15):
    path = Path(test_file_path)
    if not path.exists():
        return {"passed": False, "tests_run": 0, "failures": 1, "errors": 0, "detail": "Không tìm thấy file test"}
    source = path.read_text(encoding="utf-8", errors="replace")
    imports_api = "booking_api" in source
    proc = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", str(path), "-v"],
        cwd=str(cwd or path.parent.parent),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    output = (proc.stdout or "") + "\n" + (proc.stderr or "")
    ran_match = re.search(r"Ran\s+(\d+)\s+test", output)
    tests_run = int(ran_match.group(1)) if ran_match else 0
    ok = proc.returncode == 0 and tests_run >= 6 and imports_api
    return {
        "passed": ok,
        "tests_run": tests_run,
        "returncode": proc.returncode,
        "imports_api": imports_api,
        "tail": "\n".join(output.strip().splitlines()[-8:]),
    }


def grade_docs(doc_text):
    missing_funcs = [fn for fn in REQUIRED_FUNCTIONS if fn not in doc_text]
    missing_codes = [code for code in REQUIRED_STATUS_CODES if code not in doc_text]
    has_code_example = "```" in doc_text
    has_valid_rooms = "VALID_ROOMS" in doc_text or "P101" in doc_text
    score = (
        len(REQUIRED_FUNCTIONS) - len(missing_funcs)
        + (len(REQUIRED_STATUS_CODES) - len(missing_codes)) / len(REQUIRED_STATUS_CODES)
        + (1 if has_code_example else 0)
        + (1 if has_valid_rooms else 0)
    )
    max_score = len(REQUIRED_FUNCTIONS) + 3
    passed = not missing_funcs and not missing_codes and has_code_example and has_valid_rooms
    return {
        "passed": passed,
        "score": round(score, 2),
        "max_score": max_score,
        "missing_functions": missing_funcs,
        "missing_status_codes": missing_codes,
        "has_code_example": has_code_example,
        "has_valid_rooms": has_valid_rooms,
    }


def grade_review(review_text):
    lower = review_text.lower()
    matched = {}
    for key, pattern in REVIEW_PATTERNS.items():
        matched[key] = bool(re.search(pattern, lower, flags=re.IGNORECASE | re.DOTALL))
    found_count = sum(matched.values())
    has_evidence = any(tok in review_text for tok in ("_has_conflict", "cancel_booking", "create_booking", "get_booking", "booking_api.py"))
    has_severity = any(tok in lower for tok in ("cao", "trung bình", "thấp", "high", "medium", "low"))
    passed = found_count >= 3 and has_evidence and has_severity
    return {
        "passed": passed,
        "issues_found": found_count,
        "issues_total": len(REVIEW_PATTERNS),
        "matched": matched,
        "has_evidence": has_evidence,
        "has_severity": has_severity,
    }
