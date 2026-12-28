"""Hỏi Claude với tool_choice auto và strict, dùng lại hai tool trong tool.py. Phần này chưa chạy với API thật.

Chạy: pip install anthropic, đặt ANTHROPIC_API_KEY, rồi python goi_claude.py "BR-203 tới đâu rồi?" """
import json
import re
import sys

from run import MAX_FIXES, MAX_TURNS, SYSTEM
from tool import TOOLS, run_tool

MODEL = "claude-sonnet-5-5"  # giống Opus 5.5: ép gọi bằng any hoặc chỉ định tool thì bị lỗi 400
CLAUDE_TOOLS = [{"name": d["name"], "description": d["description"], "input_schema": d["parameters"], "strict": True}
                for d, _ in TOOLS.values()]
REMINDER = "Câu hỏi có mã issue. Hãy dùng tool get_issue_status để tra rồi mới trả lời."


def ask(client, question):
    """Trả về câu trả lời. Có mã issue mà model không gọi tool thì nhắc một lần, vẫn không gọi thì ghi rõ chưa tra."""
    messages = [{"role": "user", "content": question}]
    needs_tool = re.search(r"\bBR-?\d+", question, re.IGNORECASE)
    called, reminded, errors, results = False, False, 0, ""
    for _ in range(MAX_TURNS):
        reply = client.messages.create(
            model=MODEL, max_tokens=16000, system=SYSTEM, messages=messages, tools=CLAUDE_TOOLS,
            tool_choice={"type": "none" if errors > MAX_FIXES else "auto"})  # sửa quá số lần thì khóa tool
        messages.append({"role": "assistant", "content": reply.content})
        if reply.stop_reason == "tool_use":
            called, done = True, []
            for call in (b for b in reply.content if b.type == "tool_use"):
                result, is_error = run_tool(call.name, call.input, question, results)
                errors += is_error
                done.append({"type": "tool_result", "tool_use_id": call.id, "is_error": is_error,
                             "content": result if is_error else json.dumps(result, ensure_ascii=False)})
            messages.append({"role": "user", "content": done})  # mọi kết quả nằm chung một tin
            results += json.dumps([d["content"] for d in done])
        elif reply.stop_reason != "end_turn":  # bị cắt giữa chừng hoặc bị từ chối
            raise RuntimeError(f"Model dừng với {reply.stop_reason}")
        elif needs_tool and not called and not reminded:
            reminded = True
            messages.append({"role": "user", "content": REMINDER})
        else:
            answer = "".join(b.text for b in reply.content if b.type == "text")
            return f"(Chưa tra dữ liệu issue) {answer}" if needs_tool and not called else answer
    raise RuntimeError(f"Model chưa trả lời xong sau {MAX_TURNS} lượt")


if __name__ == "__main__":
    import anthropic
    sys.stdout.reconfigure(encoding="utf-8")
    print(ask(anthropic.Anthropic(), " ".join(sys.argv[1:]) or "BR-203 tới đâu rồi?"))
