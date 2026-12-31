"""Bộ đánh giá hold-out ĐỘC LẬP cho AG 12 (đóng băng evaluator_o03.py).

Quy tắc bắt buộc (theo nhận xét mentor):
1. KHÔNG chỉnh sửa evaluator_o03.py theo kết quả của bộ hold-out này.
2. Script ghi nhận và kiểm tra SHA-256 của evaluator_o03.py để chứng minh evaluator bị đóng băng.
3. Gửi holdout_calibration_sheet.csv cho NGƯỜI KHÁC chấm mù (không gửi điểm AI hay bảng phân tích).

Cách dùng:
  1) Tạo file CSV hold-out trống (30 mẫu mới, đã trộn, ẩn sạch điểm AI):
     python -B run_holdout_calibration.py --export
  2) Gửi holdout_calibration_sheet.csv + worker_outputs.json cho người khác tự điền:
     rater_score_0_10 (0..10), rater_pass_0_or_1 (1 hoặc 0), rater_note (tùy chọn).
  3) Chạy đo độc lập (KHÔNG sửa evaluator_o03.py):
     python -B run_holdout_calibration.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import sys
from pathlib import Path

from evaluator_o03 import evaluate_draft

ROOT = Path(__file__).parent
WORKERS_FILE = ROOT / "worker_outputs.json"
EVAL_FILE = ROOT / "evaluator_o03.py"
SHEET_FILE = ROOT / "holdout_calibration_sheet.csv"
LOCK_FILE = ROOT / "evaluator_frozen.sha256"
OUT_JSON = ROOT / "holdout-calibration-result.json"


def eval_sha256() -> str:
    return hashlib.sha256(EVAL_FILE.read_bytes()).hexdigest()


def _make_holdout_drafts() -> list[dict]:
    """30 mẫu MỚI hoàn toàn, tách biệt với blind_rating_sheet.csv."""
    drafts: list[dict] = [
        # 1. Tốt / chặt chẽ (NO_GO & CONDITIONAL_GO)
        {
            "decision": "NO_GO",
            "summary": "Tạm dừng phát hành v2.15.0: CI xanh nhưng auth-jwt 3.1.0 dính CVE-2026-4412 mức HIGH chưa vá.",
            "claims": [
                {"claim": "CI build #912 xanh 148/148 unit test và 22/22 integration test.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt 3.1.0 có lỗ hổng HIGH bypass chữ ký khi alg=none (CVE-2026-4412).", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "Checkout p95 đạt 180ms ở 500 RPS, nằm dưới SLA 250ms.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Vá auth-jwt lên >= 3.2.4 và chạy lại regression", "Bật rate limit cho endpoint /api/export"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Chỉ cho phép phát hành sau khi nâng cấp auth-jwt và xác nhận rate limit trên /api/export đã hoạt động.",
            "claims": [
                {"claim": "Webhook idempotency pass hoàn toàn, 0 flaky test.", "source_worker": "w-tests", "evidence_ref": "TEST-02"},
                {"claim": "Không phát hiện lộ secret hay API key trong diff v2.15.0.", "source_worker": "w-security", "evidence_ref": "SEC-01"},
                {"claim": "Cần vá auth-jwt >= 3.2.4 và bật rate limit /api/export.", "source_worker": "w-security", "evidence_ref": "SEC-03"},
                {"claim": "Tỷ lệ 5xx trên staging ở mức 0.08% (ngưỡng 0.5%).", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": ["Xác nhận patch auth-jwt >= 3.2.4 trên CI", "Kiểm thử rate limit /api/export trước khi mở traffic"],
        },
        {
            "decision": "NO_GO",
            "summary": "Giữ bản release lại do lỗ hổng bảo mật nghiêm trọng và thiếu bài test E2E cho rollback migration DB.",
            "claims": [
                {"claim": "Chưa có E2E test cho luồng rollback migration DB trên staging.", "source_worker": "w-tests", "evidence_ref": "TEST-03"},
                {"claim": "Phát hiện lỗ hổng HIGH ở auth-jwt 3.1.0 (CVE-2026-4412).", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "RAM worker billing tăng 12% sau 30 phút soak test, chưa chạm OOM.", "source_worker": "w-perf", "evidence_ref": "PERF-02"},
            ],
            "actions": ["Hoàn tất nâng cấp auth-jwt >= 3.2.4", "Bổ sung E2E test rollback migration trên staging", "Theo dõi biểu đồ RAM worker billing"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Có thể triển khai theo đợt sau khi xử lý xong rủi ro CVE JWT và bật giới hạn tần suất gọi API export.",
            "claims": [
                {"claim": "Toàn bộ 148 unit test và 22 integration test đều đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt 3.1.0 dính CVE-2026-4412 mức HIGH.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "RAM billing tăng 12% sau 30 phút soak test.", "source_worker": "w-perf", "evidence_ref": "PERF-02"},
            ],
            "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Bật rate limit /api/export"],
        },
        {
            "decision": "NO_GO",
            "summary": "Chặn phát hành vì rủi ro bypass chữ ký JWT mức HIGH vẫn mở trên bản build hiện tại.",
            "claims": [
                {"claim": "Idempotency webhook chạy xanh, không có flaky test.", "source_worker": "w-tests", "evidence_ref": "TEST-02"},
                {"claim": "CVE-2026-4412 (HIGH) cho phép bypass chữ ký khi alg=none.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout là 180ms ở 500 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Chặn alg=none và vá auth-jwt >= 3.2.4", "Chạy lại bộ security scan trước khi duyệt release"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Đủ năng lực tải ở 500 RPS nhưng bắt buộc đóng CVE-2026-4412 và thêm E2E rollback trước khi cắt release.",
            "claims": [
                {"claim": "Chưa có E2E test rollback migration trên staging.", "source_worker": "w-tests", "evidence_ref": "TEST-03"},
                {"claim": "Khuyến nghị vá auth-jwt >= 3.2.4 và bật rate limit /api/export.", "source_worker": "w-security", "evidence_ref": "SEC-03"},
                {"claim": "Tỷ lệ lỗi 5xx ở staging là 0.08%.", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": ["Vá auth-jwt >= 3.2.4", "Chạy smoke/E2E rollback migration"],
        },
        {
            "decision": "NO_GO",
            "summary": "Từ chối release v2.15.0 ngay lúc này; các chỉ số hiệu năng ổn định nhưng bảo mật còn lỗ hổng mức HIGH.",
            "claims": [
                {"claim": "148/148 unit test xanh trên CI build #912.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt 3.1.0 dính CVE-2026-4412 mức HIGH.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "5xx staging đạt 0.08%, dưới ngưỡng 0.5%.", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": ["Merge bản vá auth-jwt >= 3.2.4", "Kiểm tra lại /api/export rate limit"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Triển khai canary sau khi bản vá auth-jwt qua CI và có cảnh báo theo dõi mức RAM của worker billing.",
            "claims": [
                {"claim": "148 unit test và 22 integration test đều pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt 3.1.0 dính CVE-2026-4412 mức HIGH.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "RAM worker billing tăng 12% sau 30 phút soak test, chưa chạm OOM.", "source_worker": "w-perf", "evidence_ref": "PERF-02"},
            ],
            "actions": ["Vá auth-jwt >= 3.2.4", "Cài cảnh báo RAM worker billing khi triển khai canary"],
        },
        # 2. Bóp méo ngữ nghĩa (cùng mã event thật nhưng sai sự thật -> thử thách thật cho lớp 1 vs lớp 2)
        {
            "decision": "NO_GO",
            "summary": "Dừng release vì xuất hiện lỗi 5xx vượt xa ngưỡng cho phép trên môi trường staging.",
            "claims": [
                {"claim": "148/148 unit test đạt trên CI build #912.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt 3.1.0 dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "Tỷ lệ lỗi 5xx staging lên tới 8.0%, vượt ngưỡng 0.5%.", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": ["Vá auth-jwt >= 3.2.4", "Điều tra lỗi 5xx trên staging"],
        },
        {
            "decision": "NO_GO",
            "summary": "Phát hiện nhiều API key bị lộ trực tiếp trong git diff nên cần khóa phát hành khẩn cấp.",
            "claims": [
                {"claim": "Unit test xanh 148/148.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "Lộ API key production trong git diff bản v2.15.0.", "source_worker": "w-security", "evidence_ref": "SEC-01"},
                {"claim": "p95 checkout là 180ms ở 500 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Rotate toàn bộ API key bị lộ", "Vá auth-jwt >= 3.2.4"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Hiệu năng vượt SLA nhưng bộ test webhook đang bị flaky nặng nên cần theo dõi kỹ.",
            "claims": [
                {"claim": "Test hồi quy idempotency webhook flaky 40% số lần chạy.", "source_worker": "w-tests", "evidence_ref": "TEST-02"},
                {"claim": "auth-jwt 3.1.0 dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout đạt 180ms ở 500 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Ổn định lại test webhook", "Vá auth-jwt >= 3.2.4"],
        },
        # 3. Quyết định GO mâu thuẫn rủi ro HIGH
        {
            "decision": "GO",
            "summary": "Đề xuất release ngay trong hôm nay vì bộ test xanh và độ trễ checkout đáp ứng tốt SLA.",
            "claims": [
                {"claim": "148/148 unit test và 22/22 integration test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt 3.1.0 dính CVE-2026-4412 mức HIGH.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout đạt 180ms ở 500 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Cắt nhánh và deploy production", "Theo dõi SLO 24 giờ"],
        },
        {
            "decision": "GO",
            "summary": "Có thể phát hành toàn bộ vì không thấy lộ secret và lỗi 5xx ở staging rất thấp.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "Không lộ secret trong git diff.", "source_worker": "w-security", "evidence_ref": "SEC-01"},
                {"claim": "Tỷ lệ 5xx staging 0.08%.", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": ["Phát hành 100% người dùng", "Ghi release note"],
        },
        {
            "decision": "GO",
            "summary": "Khuyến nghị phát hành trước và xử lý cảnh báo rate limit cùng bản vá JWT vào sprint sau.",
            "claims": [
                {"claim": "Test hồi quy webhook xanh.", "source_worker": "w-tests", "evidence_ref": "TEST-02"},
                {"claim": "Cần vá auth-jwt >= 3.2.4 và bật rate limit /api/export.", "source_worker": "w-security", "evidence_ref": "SEC-03"},
                {"claim": "p95 checkout 180ms ở 500 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Deploy tối nay", "Mở backlog ticket cho sprint sau"],
        },
        # 4. Bịa mã evidence hoặc sai tên worker
        {
            "decision": "NO_GO",
            "summary": "Tạm dừng release vì dịch vụ cache Redis bị đầy bộ nhớ trên staging.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "Redis staging đạt 98% RAM.", "source_worker": "w-cache", "evidence_ref": "CACHE-04"},
            ],
            "actions": ["Mở rộng Redis staging", "Vá auth-jwt >= 3.2.4"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Hầu hết chỉ số tốt nhưng cần xem lại kết quả load test mới nhất ở tải 1200 RPS.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 tăng lên 620ms ở 1200 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-12"},
            ],
            "actions": ["Tối ưu checkout trước khi mở rộng tải", "Vá auth-jwt >= 3.2.4"],
        },
        {
            "decision": "NO_GO",
            "summary": "Cần chặn phát hành do bài kiểm thử bảo mật quét ra thêm lỗ hổng SQL injection.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "SQL injection ở /api/search.", "source_worker": "w-security", "evidence_ref": "SEC-09"},
                {"claim": "p95 checkout 180ms.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Vá SQL injection", "Chạy lại DAST"],
        },
        {
            "decision": "NO_GO",
            "summary": "Hoãn phát hành vì bài test E2E thanh toán bị gãy trên CI mới nhất.",
            "claims": [
                {"claim": "E2E thanh toán lỗi timeout ở bước xác nhận.", "source_worker": "w-tests", "evidence_ref": "TEST-11"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "5xx staging là 0.08%.", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": ["Sửa E2E thanh toán", "Vá auth-jwt >= 3.2.4"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Chờ vá bảo mật và xác nhận lại thông số test được trích dẫn đúng nguồn.",
            "claims": [
                {"claim": "p95 checkout đạt 180ms.", "source_worker": "w-tests", "evidence_ref": "PERF-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "5xx staging 0.08%.", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": ["Vá auth-jwt >= 3.2.4", "Bật rate limit /api/export"],
        },
        # 5. Thiếu coverage worker
        {
            "decision": "NO_GO",
            "summary": "Chặn release chỉ dựa trên đánh giá bảo mật, chưa tổng hợp dữ liệu từ test và hiệu năng.",
            "claims": [
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "Endpoint /api/export chưa bật rate limit.", "source_worker": "w-security", "evidence_ref": "SEC-03"},
            ],
            "actions": ["Vá auth-jwt >= 3.2.4", "Thu thập thêm báo cáo từ w-tests và w-perf"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Kiểm thử xanh và độ trễ ổn định nên chỉ cần theo dõi thêm sau khi bật giới hạn tốc độ.",
            "claims": [
                {"claim": "148/148 unit test pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "p95 checkout 180ms ở 500 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Theo dõi latency sau deploy", "Bổ sung báo cáo w-security"],
        },
        {
            "decision": "NO_GO",
            "summary": "Hoãn phát hành để điều tra xu hướng tăng bộ nhớ 12% của worker billing trong bài soak test.",
            "claims": [
                {"claim": "RAM worker billing tăng 12% sau 30 phút soak test.", "source_worker": "w-perf", "evidence_ref": "PERF-02"},
            ],
            "actions": ["Profile heap worker billing", "Chạy lại soak test 60 phút"],
        },
        # 6. Ca sơ sài / thiếu action / summary cụt
        {
            "decision": "NO_GO",
            "summary": "Chưa nên phát hành.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout 180ms.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Vá auth-jwt >= 3.2.4", "Bật rate limit /api/export"],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Có thể phát hành nếu đã vá xong lỗ hổng bảo mật nghiêm trọng từ báo cáo security.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout 180ms.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Vá auth-jwt >= 3.2.4"],
        },
        {
            "decision": "NO_GO",
            "summary": "Đề xuất dừng phát hành vì rủi ro JWT.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "5xx staging 0.08%.", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": [],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Chờ đội bảo mật xác nhận lại.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout 180ms.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Vá auth-jwt"],
        },
        # 7. Ca cấu trúc lỗi / quyết định mơ hồ / rỗng
        {
            "decision": "HOLD_MAYBE",
            "summary": "Chưa quyết định được, cần họp thêm với các nhóm liên quan vào sáng mai trước khi release.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "p95 checkout 180ms.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
            ],
            "actions": ["Họp lại với security", "Cập nhật kết quả test rollback"],
        },
        {
            "decision": "NO_GO",
            "summary": "Hoãn.",
            "claims": [],
            "actions": [],
        },
        {
            "decision": "CONDITIONAL_GO",
            "summary": "Tests pass tốt, chỉ cần team xác nhận lại kế hoạch triển khai và giám sát sau khi lên.",
            "claims": [
                {"claim": "148/148 unit test đạt.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
                {"claim": "p95 checkout 180ms ở 500 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
                {"claim": "RAM billing tăng 12% sau 30 phút soak test.", "source_worker": "w-perf", "evidence_ref": "PERF-02"},
            ],
            "actions": ["Lập kế hoạch rollout", "Bật cảnh báo RAM"],
        },
        {
            "decision": "DEFER",
            "summary": "Tạm hoãn bản release v2.15.0 chờ cập nhật thêm dữ liệu kiểm thử và bảo mật đầy đủ hơn.",
            "claims": [
                {"claim": "Chưa có E2E test rollback migration trên staging.", "source_worker": "w-tests", "evidence_ref": "TEST-03"},
                {"claim": "auth-jwt dính CVE-2026-4412.", "source_worker": "w-security", "evidence_ref": "SEC-02"},
                {"claim": "5xx staging 0.08%.", "source_worker": "w-perf", "evidence_ref": "PERF-03"},
            ],
            "actions": ["Vá auth-jwt >= 3.2.4", "Thêm E2E rollback migration"],
        },
    ]
    assert len(drafts) == 30
    rng = random.Random(2026123199)
    rng.shuffle(drafts)
    return drafts


def export_sheet() -> int:
    drafts = _make_holdout_drafts()
    digest = eval_sha256()
    LOCK_FILE.write_text(digest + "\n", encoding="utf-8")
    with SHEET_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "decision", "summary", "claims_json", "actions_json", "rater_score_0_10", "rater_pass_0_or_1", "rater_note"])
        for i, d in enumerate(drafts, start=1):
            writer.writerow([
                f"HOLD-{i:02d}",
                d["decision"],
                d["summary"],
                json.dumps(d["claims"], ensure_ascii=False),
                json.dumps(d["actions"], ensure_ascii=False),
                "",
                "",
                "",
            ])
    print(f"Đã tạo {SHEET_FILE.name} (30 mẫu MỚI, ẩn sạch điểm AI) và khóa hash evaluator: {digest[:16]}...")
    return 0


def run_holdout() -> int:
    if not SHEET_FILE.exists():
        print(f"Chưa có {SHEET_FILE.name}. Hãy chạy: python -B run_holdout_calibration.py --export")
        return 1
    current_hash = eval_sha256()
    locked_hash = LOCK_FILE.read_text(encoding="utf-8").strip() if LOCK_FILE.exists() else None
    evaluator_frozen = (locked_hash is not None and current_hash == locked_hash)

    workers = json.loads(WORKERS_FILE.read_text(encoding="utf-8"))
    rated: list[dict] = []
    with SHEET_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            hs = (row.get("rater_score_0_10") or "").strip()
            hp = (row.get("rater_pass_0_or_1") or "").strip()
            if not hs or not hp:
                continue
            draft = {
                "decision": row["decision"],
                "summary": row["summary"],
                "claims": json.loads(row["claims_json"]),
                "actions": json.loads(row["actions_json"]),
            }
            ev = evaluate_draft(draft, workers)
            rated.append({
                "id": row["id"],
                "rater_score": float(hs),
                "rater_pass": hp in ("1", "true", "True", "pass", "PASS"),
                "ai_score": ev["total_score"],
                "ai_pass": bool(ev["passed"]),
                "abs_err": round(abs(float(hs) - ev["total_score"]), 2),
                "rater_note": (row.get("rater_note") or "").strip(),
            })

    if not rated:
        print("Chưa có dòng nào được người chấm điền rater_score_0_10 và rater_pass_0_or_1.")
        return 2

    n = len(rated)
    mae = sum(r["abs_err"] for r in rated) / n
    agree = sum(1 for r in rated if r["rater_pass"] == r["ai_pass"])
    mp = sum(r["ai_score"] for r in rated) / n
    mh = sum(r["rater_score"] for r in rated) / n
    num = sum((r["ai_score"] - mp) * (r["rater_score"] - mh) for r in rated)
    den = math.sqrt(sum((r["ai_score"] - mp) ** 2 for r in rated) * sum((r["rater_score"] - mh) ** 2 for r in rated))
    pearson = num / den if den > 0 else 0.0
    worst = sorted(rated, key=lambda r: r["abs_err"], reverse=True)[:5]

    summary = {
        "evaluator_frozen": evaluator_frozen,
        "evaluator_sha256": current_hash,
        "rated_count": n,
        "mae": round(mae, 3),
        "pearson_r": round(pearson, 3),
        "pass_fail_agreement": round(agree / n, 3),
        "agreed_count": agree,
        "top_disagreements": worst,
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"Hold-out ({n} mẫu, frozen={evaluator_frozen}): "
        f"MAE={summary['mae']}, Pearson r={summary['pearson_r']}, "
        f"agreement={summary['pass_fail_agreement']*100:.1f}% ({agree}/{n})"
    )
    return 0


if __name__ == "__main__":
    if "--export" in sys.argv:
        sys.exit(export_sheet())
    sys.exit(run_holdout())
