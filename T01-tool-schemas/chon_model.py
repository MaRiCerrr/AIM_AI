"""Tự chọn model phù hợp cho từng câu hỏi, rồi để model đó tự gọi tool trong tool.py.

Chạy: python chon_model.py   (dùng key như run.py, ghi log-chon-model.md)

Flash-Lite đọc câu hỏi và chọn mức. Câu tra cứu thì dùng Flash-Lite, câu phải suy luận từ nhiều issue thì dùng Flash."""
import sys
import time

import run

MODELS = {"nhanh": "gemini-3.5-flash-lite", "manh": "gemini-3.5-flash"}
CHOOSE = {
    "type": "function",
    "name": "chon_model",
    "description": "Chọn mức model phù hợp để trả lời câu hỏi của người dùng về issue. Luôn gọi đúng một lần, không tự trả lời.",
    "parameters": {
        "type": "object",
        "properties": {
            "muc": {"type": "string", "enum": list(MODELS), "description": (
                "nhanh: tra cứu hoặc liệt kê, chỉ cần đọc lại dữ liệu. "
                "manh: phải so sánh, xếp ưu tiên, lập kế hoạch hoặc suy luận từ nhiều issue.")},
            "ly_do": {"type": "string", "description": "Lý do chọn, một câu ngắn bằng tiếng Việt."},
        },
        "required": ["muc", "ly_do"],
        "additionalProperties": False,
    },
}
# Câu hỏi có nhãn: mức nên được chọn
QUESTIONS = [
    ("BR-211 đang tới đâu, ai phụ trách?", "nhanh"),
    ("Những issue nào đang bị chặn?", "nhanh"),
    ("Có issue nào về email không?", "nhanh"),
    ("Các issue đang bị chặn thì nên gỡ cái nào trước? Xét cả tiến độ của issue đang chặn nó.", "manh"),
    ("Lan và Quân đang giữ những issue nào bị chặn, ai cần được hỗ trợ trước và vì sao?", "manh"),
]


def choose(key, question):
    """Trả về mức và lý do. Không nhận được lựa chọn hợp lệ thì dùng model mạnh cho chắc."""
    tools, run.TOOLS, run.MODEL = run.TOOLS, {"chon_model": (CHOOSE, None)}, MODELS["nhanh"]
    try:
        reply = run.call_model(key, [{"type": "user_input", "content": [{"type": "text", "text": question}]}])
    finally:
        run.TOOLS = tools
    for step in reply["steps"]:
        if step["type"] == "function_call" and step["arguments"].get("muc") in MODELS:
            return step["arguments"]["muc"], step["arguments"].get("ly_do", "")
    return "manh", "Không nhận được lựa chọn hợp lệ, dùng model mạnh cho chắc"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    key = run.setting("GEMINI_API_KEY")
    if not key:
        sys.exit("Thiếu GEMINI_API_KEY")
    rows, details, right = [], [], 0
    for n, (question, expected) in enumerate(QUESTIONS, 1):
        level, reason = choose(key, question)
        run.MODEL = MODELS[level]
        steps = run.ask(key, question)
        right += level == expected
        rows.append(f"| {n} | {question} | `{run.MODEL}` | {reason} | {'Đúng' if level == expected else 'SAI'} |")
        print(rows[-1])
        details.append(run.to_markdown(f"{n}. {question}", steps))
    text = "\n".join([
        "# Log tự chọn model\n", f"`python chon_model.py`, chạy lúc {time.strftime('%Y-%m-%d %H:%M')}. "
        f"Chọn đúng mức: {right}/{len(QUESTIONS)}.\n",
        "| # | Câu hỏi | Model được chọn | Lý do | Đúng nhãn |", "|---|---|---|---|---|", *rows, "", *details])
    if key in text:
        sys.exit("Log có chứa API key nên không được ghi")
    (run.ROOT / "log-chon-model.md").write_text(text, encoding="utf-8", newline="\n")
    sys.exit(0 if right == len(QUESTIONS) else 1)


if __name__ == "__main__":
    main()
