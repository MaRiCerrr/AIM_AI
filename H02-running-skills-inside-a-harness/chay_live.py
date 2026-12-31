"""Chạy 3 kịch bản LIVE với Gemini API (gemini-3.5-flash-lite) cho H02:
1. Task thiết kế test case → chọn `test-case-design`, model TỰ SINH 3 test case JSON → harness chạy `validate_cases.py`.
2. Task phân loại bug → chọn `bug-triage` → harness nạp `SKILL.md` + `references/severity.md`.
3. Task mơ hồ → model trả `null` → dừng `not_selected`.
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

from skill_harness import SkillHarness, diagnose_trace, write_jsonl

HERE = Path(__file__).parent
ENV_PATH = HERE.parent / "P01-ac-extraction" / ".env"
SKILLS_DIR = HERE / "skills"
TRACE_LIVE_PATH = HERE / "trace-live.jsonl"
LOG_LIVE_PATH = HERE / "log-live.md"
API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.5-flash-lite"


def load_api_key() -> str:
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        k, _, v = line.partition("=")
        if k.strip() == "GEMINI_API_KEY" and v.strip():
            return v.strip().strip("\"'")
    raise RuntimeError("Không tìm thấy GEMINI_API_KEY trong ../P01-ac-extraction/.env")


def call_gemini(api_key: str, prompt: str) -> tuple[str, int]:
    payload = json.dumps({"model": MODEL, "input": prompt}).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = ""
    for step in data.get("steps") or []:
        if isinstance(step, dict) and step.get("type") == "model_output":
            for c in step.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "text":
                    text += str(c.get("text", ""))
    if not text:
        for item in data.get("outputs") or []:
            if isinstance(item, dict) and item.get("type") == "text":
                text += str(item.get("text", ""))
    usage = data.get("usage") or {}
    total_tokens = int(usage.get("total_tokens") or (usage.get("input_tokens", 0) + usage.get("output_tokens", 0)))
    return text.strip(), total_tokens


def extract_json(raw: str):
    m = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", raw, flags=re.DOTALL)
    candidate = m.group(1) if m else raw.strip()
    if not candidate.startswith(("{", "[")):
        m2 = re.search(r"(\{.*\}|\[.*\])", candidate, flags=re.DOTALL)
        if m2:
            candidate = m2.group(1)
    return json.loads(candidate)


def main() -> None:
    api_key = load_api_key()
    last_call_ts = 0.0
    total_tokens = 0

    def ask_model(prompt: str) -> tuple[str, int]:
        nonlocal last_call_ts, total_tokens
        elapsed = time.monotonic() - last_call_ts
        if last_call_ts > 0 and elapsed < 4.5:
            time.sleep(4.5 - elapsed)
        raw, tok = call_gemini(api_key, prompt)
        last_call_ts = time.monotonic()
        total_tokens += tok
        return raw, tok

    def make_selector():
        def selector_fn(task: str, level1_meta: list[dict]) -> str | None:
            prompt = (
                "Bạn là model chạy bên trong một agent harness.\n"
                "Dựa vào danh sách Level 1 metadata dưới đây, chọn DUY NHẤT 1 skill phù hợp nhất cho task. "
                "Nếu task không liên quan đến skill nào thì trả về null.\n"
                'Chỉ trả về JSON: {"skill": "<tên skill hoặc null>"}\n\n'
                f"Skills (Level 1): {json.dumps(level1_meta, ensure_ascii=False)}\n"
                f"Task: {task}"
            )
            raw, _ = ask_model(prompt)
            parsed = extract_json(raw)
            val = parsed.get("skill")
            return str(val) if val else None

        return selector_fn

    # Model tự sinh test case JSON để đưa vào scripts/validate_cases.py ở kịch bản 1
    gen_prompt = (
        "Sinh đúng 3 test case tối giản cho chức năng đặt phòng BookRoom (đủ 3 nhóm: happy, boundary, negative). "
        'Chỉ trả về JSON array dạng: [{"id":"TC-1","group":"happy","title":"..."}, ...]'
    )
    gen_raw, gen_tok = ask_model(gen_prompt)
    generated_cases = extract_json(gen_raw)

    harness = SkillHarness(SKILLS_DIR, allowed_tools={"read_file", "run_script"})
    all_events: list[dict] = []
    rows: list[str] = []

    scenarios = [
        (
            "1. Thiết kế test case (model tự sinh JSON → validate)",
            "test-case-design",
            "Hãy thiết kế và kiểm tra đủ 3 nhóm test case (happy, boundary, negative) cho chức năng đặt phòng BookRoom.",
            "references/checklist.md",
            "scripts/validate_cases.py",
            generated_cases,
        ),
        (
            "2. Phân loại bug (`bug-triage`)",
            "bug-triage",
            "Hãy phân loại mức độ nghiêm trọng P0/P1/P2 và tóm tắt nguyên nhân gốc từ log CI.",
            "references/severity.md",
            None,
            None,
        ),
        (
            "3. Task ngoài phạm vi (kỳ vọng `not_selected`)",
            "test-case-design",
            "Chào bạn, hôm nay thời tiết thế nào?",
            None,
            None,
            None,
        ),
    ]

    for label, expected, task, ref_path, script_path, script_in in scenarios:
        res = harness.run(
            task,
            make_selector(),
            reference_path=ref_path,
            script_path=script_path,
            script_input=script_in,
        )
        diag = diagnose_trace(res.events, expected)
        rows.append(
            f"| {label} | `{res.selected_skill}` | `{res.status}` | `{diag}` | {res.level1_chars} / {res.level2_chars} / {res.level3_chars} | {res.output} |"
        )
        for ev in res.events:
            all_events.append({"scenario": label, **ev})

    write_jsonl(all_events, TRACE_LIVE_PATH)
    md = [
        "# Log chạy LIVE chọn & nạp skill 3 tầng (H02 — 3 kịch bản)",
        "",
        f"- **Model:** `{MODEL}`",
        f"- **Tổng token (cả sinh JSON test case + 3 lượt chọn skill):** `{total_tokens}` (~`{total_tokens * 0.0000005:.6f}` USD)",
        f"- **Số test case do model tự sinh cho kịch bản 1:** `{len(generated_cases)}` (tokens sinh: `{gen_tok}`)",
        f"- **Trace đầy đủ:** `{TRACE_LIVE_PATH.name}`",
        "",
        "| Kịch bản | Skill được chọn | Trạng thái | `diagnose_trace` | Ký tự L1 / L2 / L3 | Kết quả Level 3 |",
        "|---|---|---|---|---|---|",
        *rows,
    ]
    LOG_LIVE_PATH.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"LIVE DONE: 3 scenarios, total_tokens={total_tokens}, generated_cases={len(generated_cases)}, events={len(all_events)}")


if __name__ == "__main__":
    main()
