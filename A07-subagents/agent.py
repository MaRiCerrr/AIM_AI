"""Agent chính (coordinator) điều tra sự cố BookRoom bằng cách giao việc cho subagents.

Agent chính KHÔNG có tool đọc trực tiếp toàn bộ log; chỉ có:
- delegate_parallel: giao đồng thời các việc độc lập cho subagent (chạy song song thật).
- delegate_single: giao một việc có phụ thuộc vào kết quả trước (chạy tuần tự).
- verify_line: đọc đúng 1 dòng trong logs/ hoặc repo/ để tự kiểm chứng bằng chứng trước khi kết luận.
"""
import json

import gemini
from subagents import load_all_specs, run_delegation_batch
from tools import ReadOnlyDataStore

SYSTEM = """Bạn là agent điều phối sự cố BookRoom. Bạn KHÔNG được đọc trực tiếp toàn bộ file log; hãy giao việc nặng ngữ cảnh cho subagent có ngữ cảnh riêng:
- `log-investigator`: điều tra MỘT file log trong `logs/` (chỉ đọc `logs/`).
- `config-auditor`: đối chiếu `config.yaml` và `CHANGELOG.md` trong `repo/` (chỉ đọc `repo/`).

Quy tắc điều phối:
1. Gọi `delegate_parallel` cho các việc ĐỘC LẬP (ví dụ đọc `api-gateway.log` và `booking-worker.log` song song).
2. Chỉ sau khi nhận tóm tắt từ các `log-investigator`, mới gọi `delegate_single` cho `config-auditor` để đối chiếu nguyên nhân với cấu hình và changelog.
3. Trước khi viết báo cáo cuối, dùng `verify_line` kiểm chứng ít nhất 1 dòng bằng chứng quan trọng nhất của mỗi file log và cấu hình.
4. Viết báo cáo cuối ngắn gọn bằng tiếng Việt, nêu rõ nguyên nhân gốc của cả hai sự cố và dòng bằng chứng đã xác minh."""


MAIN_TOOLS = [
    {
        "type": "function",
        "name": "delegate_parallel",
        "description": "Giao đồng thời các việc ĐỘC LẬP cho subagents (chạy song song trên ngữ cảnh riêng).",
        "parameters": {
            "type": "object",
            "required": ["tasks"],
            "additionalProperties": False,
            "properties": {
                "tasks": {
                    "type": "array",
                    "description": "Danh sách các task độc lập",
                    "items": {
                        "type": "object",
                        "required": ["id", "subagent", "brief"],
                        "additionalProperties": False,
                        "properties": {
                            "id": {"type": "string"},
                            "subagent": {"type": "string", "description": "Tên subagent (ví dụ log-investigator)"},
                            "brief": {"type": "string", "description": "Mô tả ngắn gọn nhiệm vụ và tên file cụ thể"},
                        },
                    },
                }
            },
        },
    },
    {
        "type": "function",
        "name": "delegate_single",
        "description": "Giao một việc đơn lẻ hoặc phụ thuộc kết quả bước trước cho subagent (chạy tuần tự).",
        "parameters": {
            "type": "object",
            "required": ["id", "subagent", "brief"],
            "additionalProperties": False,
            "properties": {
                "id": {"type": "string"},
                "subagent": {"type": "string", "description": "Tên subagent (ví dụ config-auditor)"},
                "brief": {"type": "string", "description": "Mô tả nhiệm vụ kèm giả thuyết cần đối chiếu"},
                "depends_on": {"type": "string", "description": "Mã bước phụ thuộc trước đó (tùy chọn)"},
            },
        },
    },
    {
        "type": "function",
        "name": "verify_line",
        "description": "Đọc chính xác 1 dòng trong logs/ hoặc repo/ để agent chính tự kiểm chứng trích dẫn từ subagent.",
        "parameters": {
            "type": "object",
            "required": ["scope", "file", "line"],
            "additionalProperties": False,
            "properties": {
                "scope": {"type": "string", "description": "logs hoặc repo"},
                "file": {"type": "string", "description": "Tên file"},
                "line": {"type": "integer", "description": "Số dòng 1-indexed"},
            },
        },
    },
]


def _usage_tokens(data: dict) -> tuple[int, int]:
    u = data.get("usage") or {}
    inp = u.get("total_input_tokens") or u.get("input_tokens") or 0
    out = u.get("total_output_tokens") or u.get("output_tokens") or 0
    return int(inp), int(out)


def _compact_for_main(batch: dict) -> str:
    """Chỉ trả bản tóm tắt JSON + trạng thái xác minh về ngữ cảnh của agent chính (không trả transcript thô)."""
    compact = {
        "execution_mode": batch["mode"],
        "wall_ms": batch["wall_ms"],
        "results": [
            {
                "task_id": r["task_id"],
                "subagent": r["subagent"],
                "schema_ok": r["schema_ok"],
                "evidence_ok": r["evidence_ok"],
                "schema_errors": r["schema_errors"],
                "failed_evidence": [c for c in r["evidence_checks"] if not c["ok"]],
                "summary": r["summary"],
            }
            for r in batch["results"]
        ],
    }
    return json.dumps(compact, ensure_ascii=False)


def run_coordinator(task: str, store: ReadOnlyDataStore | None = None, specs=None, max_turns: int = 8, model_fn=None) -> dict:
    store = store or ReadOnlyDataStore()
    specs = specs or load_all_specs()
    call_fn = model_fn or gemini.call_model

    steps = [{"type": "user_input", "content": [{"type": "text", "text": task}]}]
    delegations: list[dict] = []
    verifications: list[dict] = []
    main_in = 0
    main_out = 0
    final_text = ""

    for turn in range(1, max_turns + 1):
        data = call_fn(SYSTEM, steps, MAIN_TOOLS, 1536)
        inp, out = _usage_tokens(data)
        main_in += inp
        main_out += out

        reply = data.get("steps") or []
        calls = [s for s in reply if s.get("type") == "function_call"]
        steps += reply

        if not calls:
            final_text = "".join(
                c.get("text", "")
                for s in reply
                if s.get("type") == "model_output"
                for c in s.get("content", [])
            )
            return {
                "status": "done",
                "turns": turn,
                "main_input_tokens": main_in,
                "main_output_tokens": main_out,
                "delegations": delegations,
                "verifications": verifications,
                "final": final_text,
            }

        for c in calls:
            name = c["name"]
            args = c.get("arguments") or {}

            if name == "delegate_parallel":
                tasks = args.get("tasks") or []
                invalid = [t["subagent"] for t in tasks if t.get("subagent") not in specs]
                if invalid:
                    result, is_err = f"Subagent không tồn tại: {invalid}", True
                else:
                    batch = run_delegation_batch(tasks, specs, store, model_fn=model_fn)
                    batch["turn"] = turn
                    delegations.append(batch)
                    result, is_err = _compact_for_main(batch), False

            elif name == "delegate_single":
                sname = args.get("subagent", "")
                if sname not in specs:
                    result, is_err = f"Subagent không tồn tại: {sname}", True
                else:
                    task_item = {
                        "id": args.get("id", sname),
                        "subagent": sname,
                        "brief": args.get("brief", ""),
                        "depends_on": [args["depends_on"]] if args.get("depends_on") else [],
                    }
                    batch = run_delegation_batch([task_item], specs, store, model_fn=model_fn)
                    batch["turn"] = turn
                    delegations.append(batch)
                    result, is_err = _compact_for_main(batch), False

            elif name == "verify_line":
                scope, file, line = args.get("scope", ""), args.get("file", ""), args.get("line", 0)
                text, is_err = store.verify_line(scope, file, line)
                verifications.append({"turn": turn, "scope": scope, "file": file, "line": line, "ok": not is_err, "line_text": text})
                result = text

            else:
                result, is_err = f"Không có tool '{name}'.", True

            steps.append({
                "type": "function_result",
                "call_id": c["id"],
                "name": name,
                "is_error": is_err,
                "result": result,
            })

    return {
        "status": "max_turns",
        "turns": max_turns,
        "main_input_tokens": main_in,
        "main_output_tokens": main_out,
        "delegations": delegations,
        "verifications": verifications,
        "final": final_text,
    }
