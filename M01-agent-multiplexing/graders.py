"""Bộ chấm xác định (deterministic graders) cho đầu ra 3 phiên M01."""
import ast
import os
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

ALLOWED_TEST_IMPORTS = frozenset({
    "unittest",
    "datetime",
    "copy",
    "json",
    "re",
    "math",
    "typing",
    "sys",
    "pathlib",
    "api_service",
    "booking_api",
    "outputs",
})

FORBIDDEN_TEST_CALLS = frozenset({
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "input",
    "breakpoint",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
    "system",
    "popen",
    "Popen",
    "check_output",
    "check_call",
    # Chặn thao tác ghi/xóa file qua pathlib
    "write_text",
    "write_bytes",
    "unlink",
    "rmdir",
    "rename",
    "replace",
    "mkdir",
    "touch",
    "chmod",
    "symlink_to",
    "hardlink_to",
    # Chặn thao tác runtime nguy hiểm qua sys
    "settrace",
    "setprofile",
    "_getframe",
})

FORBIDDEN_DUNDER_ATTRS = frozenset({
    "__builtins__",
    "__subclasses__",
    "__globals__",
    "__code__",
    "__import__",
    "__dict__",
    "__mro__",
    "__bases__",
})

REVIEW_PATTERNS = {
    "boundary_overlap": r"(_has_conflict.{0,120}(<=|>=|nối tiếp|liền kề|biên|back-to-back)|nối tiếp|liền kề|back-to-back|chồng lấn biên)",
    "missing_validation": r"(title|organizer|attendees).{0,80}(rỗng|âm|validate|kiểm tra|trống|không hợp lệ|invalid)",
    "cancel_transition": r"(cancel_booking|đã hủy|cancelled).{0,100}(hủy lại|ghi đè|409|trạng thái|idempoten)",
    "mutable_reference": r"(copy|tham chiếu|mutate|biến đổi|dict gốc|trả về trực tiếp|internal)",
    "room_validation_inconsistency": r"(check_availability).{0,120}(VALID_ROOMS|phòng không hợp lệ|không kiểm tra phòng)",
}


def inspect_untrusted_test_source(source):
    """Coi code test do model viết là untrusted input: phân tích AST trước khi chạy."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return False, [f"Lỗi cú pháp Python: {exc.msg} (dòng {exc.lineno})"]

    violations = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", 1)[0]
                if root not in ALLOWED_TEST_IMPORTS:
                    violations.append(f"Import bị chặn (dòng {node.lineno}): {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".", 1)[0]
            if node.level > 0 or mod not in ALLOWED_TEST_IMPORTS:
                violations.append(f"ImportFrom bị chặn (dòng {node.lineno}): {node.module or '.'}")
        elif isinstance(node, ast.Call):
            fn_name = None
            if isinstance(node.func, ast.Name):
                fn_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                fn_name = node.func.attr
            if fn_name in FORBIDDEN_TEST_CALLS:
                violations.append(f"Lời gọi hàm nguy hiểm bị chặn (dòng {node.lineno}): {fn_name}()")
        elif isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_DUNDER_ATTRS:
            violations.append(f"Truy cập thuộc tính dunder bị chặn (dòng {node.lineno}): {node.attr}")
    return len(violations) == 0, violations


def _minimal_env():
    """Chỉ giữ biến hệ thống tối thiểu, không rò rỉ GEMINI_API_KEY hay secret vào tiến trình test."""
    keep = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL")
    return {k: os.environ[k] for k in keep if k in os.environ}


def strip_code_fence(text):
    stripped = text.strip()
    match = re.match(r"^```(?:python|py|markdown|md)?\s*\n(.*?)\n```$", stripped, flags=re.DOTALL)
    return match.group(1).strip() if match else stripped


def grade_tests(test_file_path, cwd=None, timeout=15):
    path = Path(test_file_path).resolve()
    if not path.exists():
        return {"passed": False, "tests_run": 0, "failures": 1, "errors": 0, "detail": "Không tìm thấy file test"}
    source = path.read_text(encoding="utf-8", errors="replace")
    safe, violations = inspect_untrusted_test_source(source)
    if not safe:
        return {
            "passed": False,
            "tests_run": 0,
            "returncode": -1,
            "imports_api": "booking_api" in source,
            "blocked_untrusted_code": True,
            "violations": violations,
            "tail": "Bị chặn trước khi thực thi: " + "; ".join(violations),
        }
    imports_api = "booking_api" in source
    run_cwd = str(cwd or path.parent.parent)
    runner = (
        "import sys, unittest; "
        f"sys.path.insert(0, {run_cwd!r}); "
        f"suite = unittest.defaultTestLoader.discover(start_dir={str(path.parent)!r}, pattern={path.name!r}); "
        "res = unittest.TextTestRunner(verbosity=2).run(suite); "
        "sys.exit(0 if res.wasSuccessful() else 1)"
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "-c", runner],
        cwd=run_cwd,
        env=_minimal_env(),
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
        "blocked_untrusted_code": False,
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
