"""Tạo 8 log CI giả lập cho bài A05. Chạy lại cho ra đúng cùng dữ liệu (seed cố định).

python tao_du_lieu.py     ghi 8 file vào du-lieu/ và đáp-án.json (chỉ dùng để chấm, agent không thấy)
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "du-lieu"
LINES = 260  # mỗi log khoảng 5 nghìn token

MODULES = ["auth", "rooms", "booking", "billing", "notify", "search", "calendar", "export"]
INFO = ["resolved {n} packages from cache", "step '{s}' finished in {t}s", "collected {n} items from tests/{m}",
        "cache hit for layer {h}", "uploading artifact {m}-{n}.tar ({t} KB)", "linting {m}/handlers.py", "linting {m}/models.py",
        "checking out commit {h}", "env var {e} loaded", "docker layer {h} pulled in {t}s", "test tests/{m}/test_{m}.py::test_case_{n} PASSED"]
WARN = ["DeprecationWarning: datetime.utcnow() is deprecated ({m}/clock.py:{n})", "slow test test_case_{n} took {t}s",
        "retrying download of wheel ({n}/3)", "pip: new release available"]
STEPS = ["setup", "install", "lint", "unit", "integration", "package"]

# (id, trạng thái, nguyên nhân thật, từ khoá để chấm, các dòng lỗi thật)
BUILDS = [
    (1, "pass", None, None, []),
    (2, "fail", "thiếu thư viện holidays, pip install không cài nó vì requirements.txt thiếu", ["holidays"],
     ["ERROR tests/calendar/test_calendar.py: ModuleNotFoundError: No module named 'holidays'", "FAILED tests/calendar - collection error"]),
    (3, "fail", "không kết nối được Postgres cổng 5432, service DB chưa lên sau 30s", ["5432", "postgres"],
     ["ERROR integration: TimeoutError: could not connect to postgres:5432 after 30s", "FAILED tests/booking/test_repo.py::test_save"]),
    (4, "pass", None, None, []),
    (5, "fail", "times.duration('09:50','10:10') trả 60 thay vì 20 (đổi giờ sai)", ["expected 20", "60"],
     ["FAILED tests/booking/test_times.py::test_duration - AssertionError: expected 20 got 60", "1 failed, 41 passed"]),
    (6, "fail", "runner hết dung lượng ổ đĩa lúc đóng gói", ["No space left", "disk", "đĩa", "dung lượng"],
     ["ERROR package: OSError: [Errno 28] No space left on device: '/tmp/build/dist'", "FAILED step 'package' exit code 1"]),
    (7, "fail", "thiếu biến môi trường PAYMENT_API_URL ở job tích hợp", ["PAYMENT_API_URL"],
     ["ERROR billing/config.py:12 KeyError: 'PAYMENT_API_URL'", "FAILED tests/billing/test_charge.py::test_charge_ok - missing env var PAYMENT_API_URL"]),
    (8, "fail", "lint F821 tên Booking chưa định nghĩa ở api.py:41", ["F821"],
     ["ERROR lint: api.py:41:12: F821 undefined name 'Booking'", "FAILED step 'lint' exit code 1"]),
]


def make_log(rng, number, status, errors):
    lines = []
    for i in range(LINES):
        values = {"n": rng.randint(1, 99), "s": rng.choice(STEPS), "t": rng.randint(1, 90), "m": rng.choice(MODULES),
                  "h": f"{rng.getrandbits(32):08x}", "e": rng.choice(["CI", "LANG", "TZ", "PYTHONHASHSEED"])}
        text = rng.choice(WARN if rng.random() < 0.12 else INFO).format(**values)
        level = "WARN" if text in [w.format(**values) for w in WARN] else "INFO"
        lines.append(f"2026-12-29T0{number}:{i // 60:02d}:{i % 60:02d}Z {level} {text}")
    if status == "fail":
        at = rng.randint(LINES // 2, LINES - 20)  # lỗi nằm sâu trong log, kèm vài dòng cảnh báo gây nhiễu
        lines[at:at] = [f"2026-12-29T0{number}:59:{k:02d}Z {line}" for k, line in enumerate(errors)]
    lines.append(f"2026-12-29T0{number}:59:59Z INFO job finished: {'SUCCESS' if status == 'pass' else 'FAILURE'}")
    return "\n".join(lines) + "\n"


def main():
    OUT.mkdir(exist_ok=True)
    answers = {}
    for number, status, cause, keyword, errors in BUILDS:
        rng = random.Random(500 + number)
        name = f"build-{number:02d}.log"
        (OUT / name).write_text(make_log(rng, number, status, errors), encoding="utf-8", newline="\n")
        answers[name] = {"status": status, "cause": cause, "keyword": keyword}
    (HERE / "dap-an.json").write_text(json.dumps(answers, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã tạo {len(BUILDS)} log trong {OUT}")


if __name__ == "__main__":
    main()

