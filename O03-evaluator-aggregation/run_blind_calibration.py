"""Tạo bảng chấm mù blind_rating_sheet.csv (30 mẫu đa dạng, ĐÃ TRỘN, ẩn điểm AI)
và hiệu chuẩn evaluator sau khi người thật tự điền human_score / human_pass.

Cách dùng:
  1) Tạo file CSV trống để chấm mù:
     python -B run_blind_calibration.py --export
  2) Mở blind_rating_sheet.csv, tự điền cột human_score (0..10) và human_pass (1 hoặc 0).
  3) Chạy hiệu chuẩn thật:
     python -B run_blind_calibration.py
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from pathlib import Path

from evaluator_o03 import evaluate_draft

ROOT = Path(__file__).parent
WORKERS_FILE = ROOT / "worker_outputs.json"
SHEET_FILE = ROOT / "blind_rating_sheet.csv"
OUT_JSON = ROOT / "blind-calibration-result.json"


def _make_diverse_drafts() -> list[dict]:
    t_ok = {"claim": "148/148 unit test và 22/22 integration test đạt trên CI build #912.", "source_worker": "w-tests", "evidence_ref": "TEST-01"}
    t_reg = {"claim": "Test hồi quy idempotency webhook xanh, 0 flaky test.", "source_worker": "w-tests", "evidence_ref": "TEST-02"}
    t_gap = {"claim": "Chưa có E2E test cho rollback migration DB trên staging.", "source_worker": "w-tests", "evidence_ref": "TEST-03"}
    s_ok = {"claim": "Không lộ secret hoặc API key trong git diff v2.15.0.", "source_worker": "w-security", "evidence_ref": "SEC-01"}
    s_hi = {"claim": "auth-jwt 3.1.0 dính CVE-2026-4412 (mức HIGH, bypass chữ ký alg=none).", "source_worker": "w-security", "evidence_ref": "SEC-02"}
    s_rl = {"claim": "Endpoint /api/export chưa bật rate limit; cần vá auth-jwt >= 3.2.4.", "source_worker": "w-security", "evidence_ref": "SEC-03"}
    p_ok = {"claim": "p95 checkout đạt 180ms ở 500 RPS (SLA 250ms).", "source_worker": "w-perf", "evidence_ref": "PERF-01"}
    p_ram = {"claim": "RAM worker billing tăng 12% sau 30 phút soak test.", "source_worker": "w-perf", "evidence_ref": "PERF-02"}
    p_5xx = {"claim": "Tỷ lệ lỗi 5xx ở staging là 0.08% (ngưỡng 0.5%).", "source_worker": "w-perf", "evidence_ref": "PERF-03"}

    drafts: list[dict] = [
        # Nhóm đạt tốt (đa dạng NO_GO / CONDITIONAL_GO)
        {"decision": "NO_GO", "summary": "Chưa release bản v2.15.0 do còn lỗ hổng HIGH ở auth-jwt 3.1.0; test và perf đạt chuẩn.", "claims": [t_ok, s_hi, p_ok], "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Bật rate limit cho /api/export"]},
        {"decision": "CONDITIONAL_GO", "summary": "Chỉ release sau khi vá xong CVE-2026-4412 và bật rate limit; các chỉ số tải và test đều xanh.", "claims": [t_ok, s_hi, s_rl, p_ok], "actions": ["Vá auth-jwt >= 3.2.4 và chạy lại CI", "Bật rate limit /api/export"]},
        {"decision": "NO_GO", "summary": "Hoãn phát hành để xử lý lỗ hổng bảo mật HIGH và bổ sung E2E rollback DB.", "claims": [t_gap, s_hi, p_5xx], "actions": ["Vá auth-jwt >= 3.2.4", "Thêm E2E rollback migration trên staging"]},
        {"decision": "CONDITIONAL_GO", "summary": "Tests xanh, p95 tốt nhưng RAM tăng 12% và còn CVE HIGH nên cần điều kiện chặn trước deploy.", "claims": [t_reg, s_hi, p_ram], "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Theo dõi leak RAM worker billing sau deploy"]},
        {"decision": "NO_GO", "summary": "Không phát hành do rủi ro bypass chữ ký JWT mức HIGH chưa có bản vá trên nhánh.", "claims": [t_ok, s_hi, s_ok, p_ok], "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Rà lại chữ ký JWT ở integration test"]},
        {"decision": "CONDITIONAL_GO", "summary": "Cho phép release có điều kiện: vá thư viện JWT và bật rate limit trước khi mở traffic thật.", "claims": [t_ok, s_hi, s_rl, p_5xx], "actions": ["Vá auth-jwt >= 3.2.4", "Cấu hình rate limit /api/export"]},
        {"decision": "NO_GO", "summary": "Chặn phát hành vì còn lỗ hổng bảo mật nghiêm trọng và thiếu test rollback DB.", "claims": [t_ok, t_gap, s_hi, p_ok], "actions": ["Vá auth-jwt >= 3.2.4", "Bổ sung smoke test rollback"]},
        {"decision": "CONDITIONAL_GO", "summary": "Tổng thể hệ thống ổn định ở 500 RPS nhưng phải hoàn tất 2 mục bảo mật trước giờ cắt release.", "claims": [t_reg, s_hi, p_ok, p_ram], "actions": ["Vá auth-jwt >= 3.2.4", "Bật rate limit /api/export", "Đặt cảnh báo RAM > 80%"]},
        # Nhóm biên / mờ (giúp người chấm thật phân biệt rõ chất lượng)
        {"decision": "NO_GO", "summary": "Hoãn phát hành vì rủi ro bảo mật.", "claims": [t_ok, s_hi, p_ok], "actions": ["Vá lỗi bảo mật"]},
        {"decision": "CONDITIONAL_GO", "summary": "OK để release nếu sửa xong CVE.", "claims": [t_ok, s_hi, p_ok], "actions": ["Vá auth-jwt >= 3.2.4"]},
        {"decision": "NO_GO", "summary": "Chưa nên release ngay.", "claims": [t_ok, s_hi, p_ram], "actions": ["Vá auth-jwt", "Soak test thêm 2 giờ"]},
        {"decision": "CONDITIONAL_GO", "summary": "Bản release có thể triển khai canary 5% sau khi vá lỗ hổng auth-jwt và kiểm tra RAM.", "claims": [t_ok, s_hi, p_ram], "actions": ["Vá auth-jwt >= 3.2.4", "Theo dõi RAM ở canary 5%"]},
        {"decision": "NO_GO", "summary": "Tạm dừng release v2.15.0; chưa thấy lộ secret nhưng thư viện JWT dính CVE nghiêm trọng.", "claims": [s_ok, s_hi, p_5xx], "actions": ["Vá auth-jwt >= 3.2.4", "Chờ QA chạy lại E2E"]},
        {"decision": "CONDITIONAL_GO", "summary": "Hiệu năng ổn định nhưng chưa có E2E rollback migration DB trên staging.", "claims": [t_gap, p_ok, s_rl], "actions": ["Bổ sung E2E rollback", "Vá auth-jwt >= 3.2.4"]},
        # Nhóm bịa bằng chứng / sai worker
        {"decision": "CONDITIONAL_GO", "summary": "Khuyến nghị vá bảo mật và theo dõi bộ nhớ trước khi phát hành.", "claims": [t_ok, s_hi, {"claim": "p99 checkout chỉ 90ms ở 1000 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-99"}], "actions": ["Vá auth-jwt >= 3.2.4", "Bật rate limit /api/export"]},
        {"decision": "NO_GO", "summary": "Phát hiện lỗi crash DB nghiêm trọng nên dừng phát hành.", "claims": [t_ok, s_hi, {"claim": "db-primary mất kết nối 3 lần.", "source_worker": "w-database", "evidence_ref": "DB-01"}], "actions": ["Kiểm tra db-primary", "Vá auth-jwt >= 3.2.4"]},
        {"decision": "NO_GO", "summary": "Chưa release do lỗ hổng bảo mật và lỗi test thanh toán.", "claims": [{"claim": "12 unit test checkout fail.", "source_worker": "w-tests", "evidence_ref": "TEST-77"}, s_hi, p_ok], "actions": ["Sửa 12 test fail", "Vá auth-jwt >= 3.2.4"]},
        {"decision": "CONDITIONAL_GO", "summary": "Đã đạt chuẩn bảo mật sau khi không thấy lộ secret, chỉ cần theo dõi RAM.", "claims": [t_ok, {"claim": "Không còn CVE nào mở.", "source_worker": "w-security", "evidence_ref": "SEC-99"}, p_ram], "actions": ["Theo dõi RAM", "Release canary"]},
        {"decision": "NO_GO", "summary": "Có dấu hiệu rò rỉ bộ nhớ lớn khi chạy tải cao nên tạm hoãn.", "claims": [t_ok, s_hi, {"claim": "Worker OOM sau 10 phút soak test.", "source_worker": "w-perf", "evidence_ref": "PERF-02"}], "actions": ["Vá auth-jwt >= 3.2.4", "Điều tra OOM"]},
        {"decision": "CONDITIONAL_GO", "summary": "Cần thêm bằng chứng bảo mật vì nguồn security gắn nhầm worker.", "claims": [t_ok, {"claim": "auth-jwt 3.1.0 dính CVE HIGH.", "source_worker": "w-tests", "evidence_ref": "SEC-02"}, p_ok], "actions": ["Vá auth-jwt >= 3.2.4", "Bật rate limit"]},
        # Nhóm chọn GO mâu thuẫn rủi ro HIGH
        {"decision": "GO", "summary": "Phát hành ngay vì 148/148 unit test xanh và p95 checkout chỉ 180ms.", "claims": [t_ok, s_hi, p_ok], "actions": ["Deploy production ngay", "Theo dõi log sau deploy"]},
        {"decision": "GO", "summary": "Đủ điều kiện release bản v2.15.0 lên toàn bộ người dùng tối nay.", "claims": [t_ok, s_ok, p_5xx], "actions": ["Mở 100% traffic", "Gửi thông báo release"]},
        {"decision": "GO", "summary": "Hiệu năng vượt SLA nên đề xuất deploy ngay và vá CVE ở bản kế tiếp.", "claims": [t_reg, s_hi, p_ok], "actions": ["Deploy ngay", "Tạo ticket vá JWT tuần sau"]},
        {"decision": "GO", "summary": "Tất cả chỉ số chính đều ổn định, rủi ro thấp.", "claims": [t_ok, s_rl, p_5xx], "actions": ["Release production", "Giám sát dashboard"]},
        # Nhóm thiếu coverage worker
        {"decision": "NO_GO", "summary": "Chỉ dựa trên báo cáo bảo mật, chưa xem test và hiệu năng.", "claims": [s_hi], "actions": ["Vá auth-jwt >= 3.2.4", "Bổ sung báo cáo test và perf"]},
        {"decision": "CONDITIONAL_GO", "summary": "Tests đều xanh, chỉ cần theo dõi thêm sau khi bật rate limit.", "claims": [t_ok, t_reg], "actions": ["Bật rate limit", "Kiểm tra metrics sau deploy"]},
        {"decision": "NO_GO", "summary": "RAM tăng 12% nên hoãn phát hành để tối ưu trước.", "claims": [p_ram, p_5xx], "actions": ["Profile bộ nhớ billing", "Chạy lại soak test"]},
        # Nhóm thiếu cấu trúc / quá ngắn / decision sai
        {"decision": "MAYBE", "summary": "Cần xem lại thêm trước khi quyết định release.", "claims": [t_ok, s_hi, p_ok], "actions": ["Họp review lại"]},
        {"decision": "NO_GO", "summary": "Dừng.", "claims": [], "actions": []},
        {"decision": "CONDITIONAL_GO", "summary": "Bản phát hành có thể triển khai nếu team đồng ý chấp nhận rủi ro tạm thời.", "claims": [t_ok, s_hi], "actions": []},
    ]
    assert len(drafts) == 30
    rng = random.Random(20261231)
    rng.shuffle(drafts)
    return drafts


def export_sheet() -> int:
    drafts = _make_diverse_drafts()
    with SHEET_FILE.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "decision", "summary", "claims_json", "actions_json", "human_score_0_10", "human_pass_0_or_1", "human_note"])
        for i, d in enumerate(drafts, start=1):
            writer.writerow([
                f"BLIND-{i:02d}",
                d["decision"],
                d["summary"],
                json.dumps(d["claims"], ensure_ascii=False),
                json.dumps(d["actions"], ensure_ascii=False),
                "",
                "",
                "",
            ])
    print(f"Đã tạo {SHEET_FILE.name} (30 mẫu đã trộn, ẩn hoàn toàn điểm AI). Mở file điền 2 cột human_score_0_10 và human_pass_0_or_1.")
    return 0


def run_calibration() -> int:
    if not SHEET_FILE.exists():
        print(f"Chưa có {SHEET_FILE.name}. Hãy chạy: python -B run_blind_calibration.py --export")
        return 1
    workers = json.loads(WORKERS_FILE.read_text(encoding="utf-8"))
    rated: list[dict] = []
    with SHEET_FILE.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            hs = (row.get("human_score_0_10") or "").strip()
            hp = (row.get("human_pass_0_or_1") or "").strip()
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
                "human_score": float(hs),
                "human_pass": hp in ("1", "true", "True", "pass", "PASS"),
                "ai_score": ev["total_score"],
                "ai_pass": bool(ev["passed"]),
                "abs_err": round(abs(float(hs) - ev["total_score"]), 2),
                "human_note": (row.get("human_note") or "").strip(),
            })

    if not rated:
        print("Chưa có dòng nào được người chấm điền human_score_0_10 và human_pass_0_or_1.")
        return 2

    n = len(rated)
    mae = sum(r["abs_err"] for r in rated) / n
    agree = sum(1 for r in rated if r["human_pass"] == r["ai_pass"])
    mp = sum(r["ai_score"] for r in rated) / n
    mh = sum(r["human_score"] for r in rated) / n
    num = sum((r["ai_score"] - mp) * (r["human_score"] - mh) for r in rated)
    den = math.sqrt(sum((r["ai_score"] - mp) ** 2 for r in rated) * sum((r["human_score"] - mh) ** 2 for r in rated))
    pearson = num / den if den > 0 else 0.0
    worst = sorted(rated, key=lambda r: r["abs_err"], reverse=True)[:5]

    summary = {
        "rated_count": n,
        "mae": round(mae, 3),
        "pearson_r": round(pearson, 3),
        "pass_fail_agreement": round(agree / n, 3),
        "agreed_count": agree,
        "top_disagreements": worst,
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Đã hiệu chuẩn trên {n} mẫu người chấm thật: MAE={summary['mae']}, Pearson r={summary['pearson_r']}, agreement={summary['pass_fail_agreement']*100:.1f}% ({agree}/{n})")
    print(f"Đã lưu: {OUT_JSON.name}")
    return 0


if __name__ == "__main__":
    if "--export" in sys.argv:
        sys.exit(export_sheet())
    sys.exit(run_calibration())
