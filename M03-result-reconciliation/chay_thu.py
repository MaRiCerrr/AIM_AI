"""Chạy thật M03 · Result reconciliation:
1. Gọi 2 agent độc lập với CÙNG bối cảnh repo thật nhưng ưu tiên thiết kế khác nhau (không mớm sẵn giá trị).
2. Kiểm tra untrusted input (parse + validate schema).
3. Chạy reconciler xác định: chỉ báo đúng các mâu thuẫn thật sự phát sinh; hòa giải bằng test / evidence_quality / human_decision.
4. Chạy bộ shared_tests (gồm test concurrency đa luồng) trên IntegratedBookingAPI theo final_api_spec.json.
5. Ghi proposals/, reconciled/, run-result.json và log-reconciliation.md.
"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any

from contracts import parse_json_object, validate_proposal
import gemini
from reconciler import DEFAULT_INTEGRATION_OWNER, reconcile_proposals
from shared_tests import run_shared_tests

HERE = Path(__file__).resolve().parent
PROPOSALS_DIR = HERE / "proposals"
RECONCILED_DIR = HERE / "reconciled"
TARGET_REPO = HERE / "target_repo"

ALLOWED_SCHEMA_HINT = """Trả về DUY NHẤT 1 JSON object hợp lệ (không giải thích ngoài JSON) theo schema sau:
{
  "proposal_id": "<chuỗi ngắn>",
  "agent_role": "<vai trò>",
  "target_file": "integrated_api.py",
  "target_section": "POST /api/v1/bookings",
  "summary": "<1 câu tóm tắt đề xuất>",
  "endpoint": "<chữ ký route/endpoint bạn đề xuất>",
  "api_spec": {
    "field_case": "snake_case" | "camelCase",
    "create_status": 200 | 201,
    "idempotent_replay_status": 200 | 201 | 409,
    "conflict_status": 400 | 409 | 422,
    "interval_mode": "half_open" | "closed",
    "cancel_mode": "soft_cancel" | "hard_delete",
    "error_envelope": "rfc7807" | "simple_message",
    "requires_utc_tz": true | false,
    "pagination_style": "cursor" | "offset"
  },
  "factual_claims": {
    "supports_idempotency_key": true | false,
    "has_thread_lock": true | false,
    "cancel_mode": "soft_cancel" | "hard_delete",
    "requires_utc_tz": true | false
  },
  "rationale": "<lý do thiết kế chi tiết >= 20 ký tự>"
}"""


def _build_worker_prompt(mandate: str, proposal_id: str, role: str, store_code: str, contract_text: str) -> tuple[str, str]:
    system = (
        f"Bạn là {role} độc lập. Hãy thiết kế đề xuất API cho dịch vụ đặt phòng BookRoom "
        f"dựa trên mã nguồn thật bên dưới và ưu tiên kỹ thuật của vai trò bạn. "
        f"Không cần cố đồng thuận hay cố tạo mâu thuẫn giả với agent khác — hãy chọn phương án bạn thực sự cho là tốt nhất.\n"
        f"{ALLOWED_SCHEMA_HINT}"
    )
    prompt = (
        f"Proposal ID bắt buộc: {proposal_id}\n"
        f"Agent role bắt buộc: {role}\n\n"
        f"=== ƯU TIÊN VAI TRÒ CỦA BẠN ===\n{mandate}\n\n"
        f"=== BỐI CẢNH HIỆN CÓ (target_repo/api_contract_v0.json) ===\n{contract_text}\n\n"
        f"=== MÃ NGUỒN HIỆN CÓ (target_repo/booking_store.py) ===\n{store_code}\n"
    )
    return system, prompt


def _call_proposal_worker(proposal_id: str, role: str, mandate: str, store_code: str, contract_text: str) -> tuple[dict[str, Any], dict[str, Any]]:
    system, prompt = _build_worker_prompt(mandate, proposal_id, role, store_code, contract_text)
    max_attempts = 2
    last_error = ""
    total_in = 0
    total_out = 0
    total_tok = 0
    total_latency = 0.0

    for attempt in range(1, max_attempts + 1):
        p = prompt if attempt == 1 else f"{prompt}\n\nLẦN THỬ TRƯỚC BỊ LỖI HỢP ĐỒNG: {last_error}. Hãy sửa đúng schema JSON."
        resp = gemini.call_model(system, p, output_tokens=1500)
        usage = gemini.extract_usage(resp)
        total_in += usage["input_tokens"]
        total_out += usage["output_tokens"]
        total_tok += usage["total_tokens"]
        total_latency = round(total_latency + float(resp.get("_latency_s", 0.0)), 2)

        raw = gemini.extract_text(resp)
        parsed, parse_err = parse_json_object(raw)
        if parse_err or parsed is None:
            last_error = parse_err or "Không parse được JSON"
            continue

        # Bắt buộc giữ đúng định danh phiên và target file thật để audit.
        parsed["proposal_id"] = proposal_id
        parsed["agent_role"] = role
        parsed["target_file"] = "integrated_api.py"
        parsed["target_section"] = "POST /api/v1/bookings"
        errs = validate_proposal(parsed)
        if not errs:
            telemetry = {
                "proposal_id": proposal_id,
                "agent_role": role,
                "attempts": attempt,
                "input_tokens": total_in,
                "output_tokens": total_out,
                "total_tokens": total_tok,
                "latency_s": total_latency,
                "valid_contract": True,
            }
            return parsed, telemetry
        last_error = "; ".join(errs)

    raise RuntimeError(f"Worker {proposal_id} fail sau {max_attempts} lần: {last_error}")


def _render_merge_conflict_diff(prop_a: dict, prop_b: dict) -> str:
    """Sinh file diff có dấu xung đột chuẩn git (<<<<<<< / ======= / >>>>>>>) cho cùng mục tiêu chỉnh sửa."""
    lines = [
        f"diff --git a/{prop_a['target_file']} b/{prop_b['target_file']}",
        f"--- a/{prop_a['target_file']}",
        f"+++ b/{prop_b['target_file']}",
        f"@@ section: {prop_a['target_section']} @@",
        f"<<<<<<< {prop_a['proposal_id']} ({prop_a['agent_role']})",
        f"endpoint: {prop_a['endpoint']}",
        json.dumps(prop_a["api_spec"], ensure_ascii=False, indent=2),
        "=======",
        f"endpoint: {prop_b['endpoint']}",
        json.dumps(prop_b["api_spec"], ensure_ascii=False, indent=2),
        f">>>>>>> {prop_b['proposal_id']} ({prop_b['agent_role']})",
        "",
    ]
    return "\n".join(lines)


def _render_decision_markdown(run_id: str, prop_a: dict, prop_b: dict, rec: dict, shared: dict) -> str:
    log = rec["decision_log"]
    owner = log["integration_owner"]
    scores = log["candidate_test_scores"]
    lines = [
        "# Báo cáo Hòa giải Kết quả — M03 · Result reconciliation",
        "",
        f"- **Run ID:** `{run_id}`",
        f"- **Integration Owner (duy nhất):** **{owner['name']}** — *{owner['role']}*",
        f"- **Hai đề xuất đầu vào:** `{prop_a['proposal_id']}` (`{prop_a['agent_role']}`) vs `{prop_b['proposal_id']}` (`{prop_b['agent_role']}`)",
        f"- **Điểm shared_tests độc lập từng đề xuất:** A = `{scores['proposal_a']['passed']}/{scores['proposal_a']['total']}`"
        + (f" (fail: `{', '.join(scores['proposal_a']['failed'])}`)" if scores['proposal_a']['failed'] else "")
        + f" | B = `{scores['proposal_b']['passed']}/{scores['proposal_b']['total']}`"
        + (f" (fail: `{', '.join(scores['proposal_b']['failed'])}`)" if scores['proposal_b']['failed'] else ""),
        f"- **Tổng số mâu thuẫn phát hiện:** `{log['total_conflicts']}` "
        f"(`textual_merge={log['by_type']['textual_merge']}`, `semantic={log['by_type']['semantic']}`, `factual={log['by_type']['factual']}`)",
        f"- **Phương thức xử lý:** `test={log['by_method']['test']}`, `evidence_quality={log['by_method']['evidence_quality']}`, `human_decision={log['by_method']['human_decision']}`",
        f"- **Kết quả shared tests sau hợp nhất:** **`{shared['passed']}/{shared['total']}`** (`all_passed={shared['all_passed']}`)",
        "",
        "## 1. Bảng mâu thuẫn và quyết định cuối",
        "",
        "| ID | Loại | Trường | Đề xuất A | Đề xuất B | Giá trị cuối | Cách xử lý | Người/Cơ chế quyết định | Lý do |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for d in log["decisions"]:
        val = d.get("resolved_value", d.get("winner"))
        lines.append(
            f"| `{d['conflict_id']}` | `{d['conflict_type']}` | `{d['field']}` | `{d['proposal_a']}` | `{d['proposal_b']}` | "
            f"`{val}` | `{d['resolution_method']}` | `{d['decided_by']}` | {d['reason']} |"
        )

    lines += [
        "",
        "## 2. Bằng chứng xác minh (source probes & shared tests)",
        "",
    ]
    for d in log["decisions"]:
        lines.append(f"- **`{d['conflict_id']}` (`{d['field']}`):** " + " ; ".join(d["evidence"]))

    lines += [
        "",
        "## 3. Kết quả kiểm thử tích hợp chung (`shared_tests.py`)",
        "",
        "| Test case | Trạng thái | Chi tiết |",
        "|---|---|---|",
    ]
    for c in shared["checks"]:
        status = "PASS" if c["passed"] else "FAIL"
        lines.append(f"| `{c['name']}` | **{status}** | {c['detail']} |")

    lines += [
        "",
        "## 4. Đặc tả cuối đã ký (`final_api_spec.json`)",
        "",
        "```json",
        json.dumps(rec["final_api_spec"], ensure_ascii=False, indent=2),
        "```",
        "",
    ]
    return "\n".join(lines)


def _render_run_log(summary: dict, rec: dict, shared: dict) -> str:
    log = rec["decision_log"]
    lines = [
        "# Log chạy thật — M03 · Result reconciliation",
        "",
        f"- **Thời điểm chạy:** `{summary['run_at']}`",
        f"- **Run ID:** `{summary['run_id']}`",
        f"- **Model:** `{summary['model']}`",
        f"- **Integration Owner:** `{log['integration_owner']['name']}` (`{log['integration_owner']['role']}`)",
        f"- **Tổng token (2 proposal worker):** `{summary['total_tokens']}` (`in={summary['total_input_tokens']}`, `out={summary['total_output_tokens']}`)",
        f"- **Tổng xung đột thực tế phát hiện & xử lý:** `{log['total_conflicts']}` "
        f"(`textual_merge={log['by_type']['textual_merge']}`, `semantic={log['by_type']['semantic']}`, `factual={log['by_type']['factual']}`)",
        f"- **Phương thức xử lý:** `test={log['by_method']['test']}`, `evidence_quality={log['by_method']['evidence_quality']}`, `human_decision={log['by_method']['human_decision']}`",
        f"- **Shared tests sau hợp nhất:** **`{shared['passed']}/{shared['total']}`**",
        "",
        "## Telemetry từng agent đề xuất",
        "",
        "| Proposal ID | Agent role | Attempts | Input tokens | Output tokens | Total tokens | Độ trễ | Hợp đồng |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for w in summary["workers"]:
        lines.append(
            f"| `{w['proposal_id']}` | `{w['agent_role']}` | {w['attempts']} | {w['input_tokens']} | "
            f"{w['output_tokens']} | {w['total_tokens']} | {w['latency_s']}s | {'Đạt' if w['valid_contract'] else 'Lỗi'} |"
        )
    lines += [
        "",
        "## Liên kết artifact đã sinh",
        "- Proposal A: [`proposals/agent_a_proposal.json`](proposals/agent_a_proposal.json)",
        "- Proposal B: [`proposals/agent_b_proposal.json`](proposals/agent_b_proposal.json)",
        "- Danh sách xung đột: [`reconciled/conflicts.json`](reconciled/conflicts.json)",
        "- Nhật ký quyết định: [`reconciled/decision_log.json`](reconciled/decision_log.json)",
        "- Đặc tả API cuối: [`reconciled/final_api_spec.json`](reconciled/final_api_spec.json)",
        "- Báo cáo hòa giải: [`reconciled/INTEGRATION_DECISION.md`](reconciled/INTEGRATION_DECISION.md)",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    PROPOSALS_DIR.mkdir(exist_ok=True)
    RECONCILED_DIR.mkdir(exist_ok=True)
    run_id = datetime.now().strftime("m03-%Y%m%d-%H%M%S")

    # Cả 2 agent đọc CHÍNH XÁC cùng repo thật (api_contract_v0.json + booking_store.py),
    # nhưng nhận 2 yêu cầu nghiệp vụ cạnh tranh nhau trong thực tế về hành vi đặt phòng & retry.
    contract_text = (TARGET_REPO / "api_contract_v0.json").read_text(encoding="utf-8")
    store_code = (TARGET_REPO / "booking_store.py").read_text(encoding="utf-8")

    mandate_a = (
        "Bạn đại diện team Vận hành phòng họp (Facilities Ops). "
        "Yêu cầu nghiệp vụ ưu tiên: tránh rủi ro hai cuộc họp sát giờ dẫm chân nhau (cân nhắc chính sách khoảng thời gian đóng để không cho đặt chạm biên), "
        "xử lý chặt tay khi nhận lại yêu cầu trùng khóa idempotency (từ chối rõ ràng thay vì âm thầm trả lại bản ghi cũ), "
        "và trả thông báo lỗi ngắn gọn dễ hiển thị trực tiếp lên màn hình phòng họp."
    )
    mandate_b = (
        "Bạn đại diện team Mobile & Backend Platform. "
        "Yêu cầu nghiệp vụ ưu tiên: tối đa hóa hiệu suất phòng họp (cho phép đặt nối tiếp liền kề 09:00-10:00 rồi 10:00-11:00 đúng SLA v0), "
        "retry mạng di động an toàn không lỗi giả khi gửi lặp cùng idempotency_key, "
        "tuân thủ chuẩn HTTP/RFC 7807 cho mọi lỗi và giữ tương thích ngược client cũ."
    )

    print("Đang chạy Agent A (facilities-ops-designer)...")
    prop_a, tel_a = _call_proposal_worker("M03-PROP-A", "facilities-ops-designer", mandate_a, store_code, contract_text)
    print(f"  -> A OK: tokens={tel_a['total_tokens']}, latency={tel_a['latency_s']}s")

    print("Đang chạy Agent B (mobile-platform-designer)...")
    prop_b, tel_b = _call_proposal_worker("M03-PROP-B", "mobile-platform-designer", mandate_b, store_code, contract_text)
    print(f"  -> B OK: tokens={tel_b['total_tokens']}, latency={tel_b['latency_s']}s")

    (PROPOSALS_DIR / "agent_a_proposal.json").write_text(json.dumps(prop_a, ensure_ascii=False, indent=2), encoding="utf-8")
    (PROPOSALS_DIR / "agent_b_proposal.json").write_text(json.dumps(prop_b, ensure_ascii=False, indent=2), encoding="utf-8")

    rec = reconcile_proposals(prop_a, prop_b, integration_owner=DEFAULT_INTEGRATION_OWNER)
    shared = run_shared_tests(rec["final_api_spec"])

    (RECONCILED_DIR / "conflicts.json").write_text(json.dumps(rec["conflicts"], ensure_ascii=False, indent=2), encoding="utf-8")
    (RECONCILED_DIR / "decision_log.json").write_text(json.dumps(rec["decision_log"], ensure_ascii=False, indent=2), encoding="utf-8")
    (RECONCILED_DIR / "final_api_spec.json").write_text(json.dumps(rec["final_api_spec"], ensure_ascii=False, indent=2), encoding="utf-8")
    if any(c["conflict_type"] == "textual_merge" for c in rec["conflicts"]):
        (RECONCILED_DIR / "merge_conflict.diff").write_text(_render_merge_conflict_diff(prop_a, prop_b), encoding="utf-8")
    (RECONCILED_DIR / "INTEGRATION_DECISION.md").write_text(
        _render_decision_markdown(run_id, prop_a, prop_b, rec, shared), encoding="utf-8"
    )

    summary = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "run_id": run_id,
        "model": gemini.MODEL,
        "integration_owner": DEFAULT_INTEGRATION_OWNER,
        "total_tokens": tel_a["total_tokens"] + tel_b["total_tokens"],
        "total_input_tokens": tel_a["input_tokens"] + tel_b["input_tokens"],
        "total_output_tokens": tel_a["output_tokens"] + tel_b["output_tokens"],
        "workers": [tel_a, tel_b],
        "conflicts_by_type": rec["decision_log"]["by_type"],
        "resolutions_by_method": rec["decision_log"]["by_method"],
        "candidate_test_scores": rec["decision_log"]["candidate_test_scores"],
        "shared_tests": {"passed": shared["passed"], "total": shared["total"], "all_passed": shared["all_passed"]},
    }
    (HERE / "run-result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "log-reconciliation.md").write_text(_render_run_log(summary, rec, shared), encoding="utf-8")
    print(
        f"Hoàn tất M03! conflicts={rec['decision_log']['total_conflicts']} "
        f"({rec['decision_log']['by_type']}), shared_tests={shared['passed']}/{shared['total']}, "
        f"tokens={summary['total_tokens']}"
    )


if __name__ == "__main__":
    main()
