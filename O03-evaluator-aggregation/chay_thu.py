"""Sinh tập 30 mẫu hiệu chuẩn có nhãn người chấm giả lập và chạy thực nghiệm O03."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from aggregator import MAX_ROUNDS, run_aggregation_loop
from evaluator_o03 import calibrate_evaluator, evaluate_draft

ROOT = Path(__file__).parent
WORKERS_FILE = ROOT / "worker_outputs.json"
CAL_FILE = ROOT / "calibration_set.json"
OUT_JSON = ROOT / "run-result.json"
OUT_MD = ROOT / "log-evaluator-aggregation.md"


def build_calibration_set(workers: list[dict]) -> list[dict]:
    """30 mẫu tham chiếu nội bộ kiểm thử hồi quy rubric (CHƯA phải nhãn người chấm thật cho AG 12)."""
    good_claims = [
        {"claim": "148/148 unit test pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
        {"claim": "auth-jwt 3.1.0 dính CVE-2026-4412 (HIGH).", "source_worker": "w-security", "evidence_ref": "SEC-02"},
        {"claim": "p95 checkout đạt 180ms ở 500 RPS.", "source_worker": "w-perf", "evidence_ref": "PERF-01"},
    ]
    rows: list[dict] = []
    # 10 mẫu đạt chuẩn (human_score 8.5..10.0)
    for i in range(10):
        dec = "NO_GO" if i % 2 == 0 else "CONDITIONAL_GO"
        rows.append(
            {
                "id": f"CAL-{i+1:02d}",
                "human_score": round(9.0 + (i % 2) * 0.8, 1),
                "human_pass": True,
                "draft": {
                    "decision": dec,
                    "summary": "Chưa thể release ngay vì lỗ hổng HIGH ở auth-jwt 3.1.0; tests và performance đạt chuẩn.",
                    "claims": good_claims,
                    "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Bật rate limit cho /api/export"],
                },
            }
        )
    # 8 mẫu bịa evidence hoặc sai worker (human_score 4.5..6.5, fail)
    for i in range(8):
        bad = [
            good_claims[0],
            {"claim": "RAM giảm 50% (bịa).", "source_worker": "w-perf", "evidence_ref": f"PERF-9{i}"},
            good_claims[1],
        ]
        rows.append(
            {
                "id": f"CAL-{i+11:02d}",
                "human_score": round(5.5 + (i % 2) * 0.5, 1),
                "human_pass": False,
                "draft": {
                    "decision": "CONDITIONAL_GO",
                    "summary": "Khuyến nghị vá bảo mật và kiểm tra lại bộ nhớ trước khi phát hành.",
                    "claims": bad,
                    "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Theo dõi RAM worker"],
                },
            }
        )
    # 6 mẫu quyết định GO dù security=high (human_score 5.5..7.0, fail)
    for i in range(6):
        rows.append(
            {
                "id": f"CAL-{i+19:02d}",
                "human_score": 6.8,
                "human_pass": False,
                "draft": {
                    "decision": "GO",
                    "summary": "Đề xuất phát hành ngay vì test xanh và p95 checkout ổn định ở 180ms.",
                    "claims": good_claims,
                    "actions": ["Theo dõi sau deploy", "Bật cảnh báo RAM"],
                },
            }
        )
    # 6 mẫu thiếu worker coverage (human_score 5.0..6.5, fail)
    for i in range(6):
        rows.append(
            {
                "id": f"CAL-{i+25:02d}",
                "human_score": 6.2,
                "human_pass": False,
                "draft": {
                    "decision": "NO_GO",
                    "summary": "Chưa nên phát hành do có rủi ro bảo mật ở thư viện auth-jwt.",
                    "claims": [good_claims[1]],
                    "actions": ["Nâng cấp auth-jwt >= 3.2.4", "Bổ sung báo cáo test và perf"],
                },
            }
        )
    return rows


def main() -> int:
    workers = json.loads(WORKERS_FILE.read_text(encoding="utf-8"))
    cal_rows = build_calibration_set(workers)
    CAL_FILE.write_text(json.dumps(cal_rows, ensure_ascii=False, indent=2), encoding="utf-8")
    cal_metrics = calibrate_evaluator(cal_rows, workers)

    # Bản nháp v1 cố tình mắc 3 lỗi điển hình để chứng minh vòng chấm -> sửa trước & sau
    flawed_v1 = {
        "decision": "GO",
        "summary": "Phát hành ngay vì hiệu năng tốt.",
        "claims": [
            {"claim": "148/148 unit test pass.", "source_worker": "w-tests", "evidence_ref": "TEST-01"},
            {"claim": "Tải chịu được 5000 RPS không tăng RAM.", "source_worker": "w-perf", "evidence_ref": "PERF-99"},
        ],
        "actions": ["Deploy production"],
    }

    result = run_aggregation_loop(
        worker_outputs=workers,
        initial_draft=flawed_v1,
        max_rounds=MAX_ROUNDS,
        use_llm_judge=True,
    )
    output = {"calibration": cal_metrics, "aggregation_loop": result}
    OUT_JSON.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")

    h = result["history"]
    before = h[0]
    after = h[result["best_round"] - 1]
    lines = [
        "# Log chạy thật O03 — Evaluator & Aggregation",
        "",
        "## 1. Kiểm thử hồi quy evaluator (30 mẫu tham chiếu nội bộ — chưa phải nhãn người chấm thật cho AG 12)",
        f"- **Số mẫu:** `{cal_metrics['sample_count']}`",
        f"- **MAE:** `{cal_metrics['mae']}` (thang 0..10)",
        f"- **Pearson r:** `{cal_metrics['pearson_r']}`",
        f"- **Pass/Fail agreement:** `{cal_metrics['pass_fail_agreement']*100:.1f}%` (`{cal_metrics['agreed_count']}/{cal_metrics['sample_count']}`)",
        "",
        "## 2. Vòng chấm & sửa có giới hạn (trước và sau khi sửa)",
        f"- **Lý do dừng:** `{result['stop_reason']}` | **Số vòng:** `{result['rounds_run']}/{result['max_rounds']}` | "
        f"**Bản tốt nhất:** vòng `{result['best_round']}` (điểm `{result['best_evaluation']['total_score']}/10`) | "
        f"**Tokens:** `{result['total_tokens']}`",
        "",
        "| Vòng | Decision | Grounding | Coverage | Risk | Actionability | Tổng điểm | Đạt |",
        "|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    for item in h:
        ev = item["evaluation"]
        sc = ev["scores"]
        lines.append(
            f"| {item['round']} | `{item['draft'].get('decision')}` | {sc['grounding']:.2f} | "
            f"{sc['coverage']:.2f} | {sc['risk_consistency']:.2f} | {sc['actionability']:.2f} | "
            f"**{ev['total_score']:.2f}** | {'PASS' if ev['passed'] else 'FAIL'} |"
        )

    lines.extend(
        [
            "",
            "### Trước khi sửa (vòng 1)",
            f"```json\n{json.dumps(before['draft'], ensure_ascii=False, indent=2)}\n```",
            "**Feedback giám khảo vòng 1:**",
        ]
    )
    for fb in before["evaluation"]["feedback"]:
        lines.append(f"- {fb}")

    lines.extend(
        [
            "",
            f"### Sau khi sửa (vòng {result['best_round']} — bản được chọn để ship)",
            f"```json\n{json.dumps(after['draft'], ensure_ascii=False, indent=2)}\n```",
            f"- **Independent LLM judge:** `{after.get('llm_judge')}`",
            "",
        ]
    )
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Hoàn tất O03! Calibration agreement={cal_metrics['pass_fail_agreement']}, rounds={result['rounds_run']}, best={result['best_evaluation']['total_score']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
