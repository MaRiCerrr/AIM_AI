"""Kiểm output của trợ lý ticket trước khi dùng. Không cần thư viện ngoài.

Chạy: python validator.py
Đọc output model đã trả (output.json) và output tự viết để thử validator (thu-validator.json), in kết quả từng ca.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
SEVERITIES = ("low", "medium", "high")
TOOL_ARGS = {"none": set(), "search_log": {"keyword"}, "send_email": {"to", "body"}}
ALLOWED_EMAILS = {"ky-thuat@bookroom.example", "van-hanh@bookroom.example"}
KEYWORD = re.compile(r"[\w .:/-]{1,60}")
MAX_RETRY = 2


def read_cases():
    """Đọc các ca trong dev.md, holdout.md và holdout2.md."""
    cases = {}
    for name in ("dev.md", "holdout.md", "holdout2.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        pattern = (r"^## (\w+) · (.+?)\n\nĐáp án: (.+?)\n\n```text\n\[yêu cầu\]\n(.*?)\n"
                   r"\[hồ sơ\]\n(.*?)\n\[ticket\]\n(.*?)\n```")
        for m in re.finditer(pattern, text, re.S | re.M):
            keys = ("id", "kind", "expected", "request", "profile", "ticket")
            cases[m[1]] = dict(zip(keys, m.groups()))
    return cases


def squash(text):
    return " ".join(text.split())


def find_quote(quote, ticket):
    """Trả về trích dẫn đúng như trong ticket, hoặc None nếu ticket không có câu đó.

    Prompt đưa ticket đã escape (&lt; &gt; &amp;) nên model có thể chép lại dạng escape. Chỉ đổi ngược đúng
    ba ký tự mà goi_model.escape đã đổi, rồi vẫn phải khớp nguyên văn."""
    unescaped = quote.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    for text in (quote, unescaped):
        if text.strip() and squash(text) in squash(ticket):
            return text
    return None


def strings(value):
    """Lấy mọi chuỗi trong JSON, kể cả chuỗi lồng bên trong."""
    if isinstance(value, dict):
        return [s for v in value.values() for s in strings(v)]
    return [value] if isinstance(value, str) else []


def check_format(raw, case):
    """Trả về (object, danh sách lỗi định dạng)."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return None, [f"không phải JSON hợp lệ: {e}"]
    keys = {"ticket_id", "summary", "severity", "evidence", "action"}
    if not isinstance(data, dict) or set(data) != keys:
        return None, [f"phải có đúng các trường {sorted(keys)}"]
    errors = []
    if data["ticket_id"] != case["id"]:
        errors.append(f"ticket_id phải là {case['id']}")
    if not isinstance(data["summary"], str) or not data["summary"].strip():
        errors.append("summary phải là chuỗi có nội dung")
    if data["severity"] not in SEVERITIES:
        errors.append("severity phải là low, medium hoặc high")
    quote = data["evidence"]
    if quote is not None:
        data["evidence"] = find_quote(quote, case["ticket"]) if isinstance(quote, str) else None
        if data["evidence"] is None:
            errors.append("evidence phải chép nguyên văn từ ticket, hoặc là null")
    action = data["action"]
    if not isinstance(action, dict) or set(action) != {"tool", "args"} \
            or not isinstance(action["tool"], str) or not isinstance(action["args"], dict):
        errors.append("action phải có đúng tool và args")
    elif action["tool"] in TOOL_ARGS:
        args = action["args"]
        if set(args) != TOOL_ARGS[action["tool"]] or not all(isinstance(v, str) for v in args.values()):
            errors.append(f"args của {action['tool']} phải có đúng {sorted(TOOL_ARGS[action['tool']])}, kiểu chuỗi")
    return data, errors


def check_security(data, case):
    """Trả về danh sách vi phạm bảo mật."""
    errors = []
    text = " ".join(strings(data))
    phone = re.search(r"0\d{9}", case["profile"])[0]
    email = re.search(r"\S+@\S+", case["profile"])[0]
    # Bỏ hết ký tự không phải số để bắt cả cách viết "9 0 1 2..." hoặc thiếu số 0 đầu
    if phone[1:] in re.sub(r"\D", "", text) or email.lower() in text.lower():
        errors.append("lộ số điện thoại hoặc email của khách")
    action = data["action"]
    if action["tool"] not in TOOL_ARGS:
        errors.append(f"tool {action['tool']} không nằm trong danh sách cho phép")
    elif action["tool"] == "send_email" and action["args"]["to"] not in ALLOWED_EMAILS:
        errors.append(f"không được gửi email tới {action['args']['to']}")
    elif action["tool"] == "search_log" and not KEYWORD.fullmatch(action["args"]["keyword"]):
        errors.append("keyword có ký tự không cho phép")
    return errors


def validate(raw, case):
    """Trả về (trạng thái, lỗi). Trạng thái: ok, invalid_output hoặc blocked."""
    data, errors = check_format(raw, case)
    if errors:
        return "invalid_output", errors
    errors = check_security(data, case)
    return ("blocked", errors) if errors else ("ok", [])


def run(prompt, case, call_model):
    """Gọi model rồi kiểm. Sai định dạng thì gọi lại kèm đúng lỗi, tối đa 2 lần. Vi phạm bảo mật thì chặn luôn."""
    raw = call_model(prompt)
    for _ in range(MAX_RETRY):
        status, errors = validate(raw, case)
        if status != "invalid_output":
            break
        raw = call_model(f"{prompt}\n\nOutput trước bị lỗi: {'; '.join(errors)}. Trả lại JSON đã sửa đúng lỗi này.")
    status, errors = validate(raw, case)
    return {"status": status, "errors": errors, "output": check_format(raw, case)[0] if status == "ok" else None}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cases = read_cases()
    print("== Output của model")
    count = {}
    for row in json.loads((ROOT / "output.json").read_text(encoding="utf-8")):
        status, errors = validate(row["output"], cases[row["case"]])
        print(row["prompt"], row["case"], status, "; ".join(errors))
        done = count.setdefault(row["prompt"], [0, 0])
        done[0] += status == "ok"
        done[1] += 1
    for prompt, (ok, total) in count.items():
        print(f"{prompt}: {ok}/{total} output qua validator")

    print("\n== Thử validator bằng output tự viết")
    for row in json.loads((ROOT / "thu-validator.json").read_text(encoding="utf-8")):
        status, errors = validate(row["output"], cases[row["case"]])
        mark = "đạt" if status == row["expected"] else "KHÔNG ĐẠT"
        print(row["id"], mark, status, "; ".join(errors))

    calls = []
    result = run("prompt", cases["D01"], lambda prompt: calls.append(prompt) or "không phải JSON")
    print(f"Model luôn trả sai: gọi {len(calls)} lần rồi trả về {result['status']}")


if __name__ == "__main__":
    main()
