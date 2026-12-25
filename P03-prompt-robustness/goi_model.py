"""Điền prompt từ file mẫu và ghi log mỗi lần gọi model. Không cần thư viện ngoài.

- Thiếu biến, thừa biến hoặc biến không phải chuỗi thì báo lỗi, không gọi model.
- Dữ liệu người dùng được escape, nên ticket không tự đóng được thẻ <ticket>.
- Mỗi lần gọi ghi một dòng vào log-goi-model.jsonl: id, version, hash của file mẫu.

Chạy thử: python goi_model.py
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent
LOG = ROOT / "log-goi-model.jsonl"
TEMPLATE_ID = "ticket-assistant"
VARIABLE = re.compile(r"\{\{(\w+)\}\}")


def escape(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def load_template(version):
    """Trả về nội dung file mẫu và thông tin để ghi log."""
    text = (ROOT / f"prompt-{version}.md").read_text(encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return text, {"template_id": TEMPLATE_ID, "version": version, "template_sha256": digest}


def render(template, values):
    """Điền biến một lượt, nên {{...}} nằm trong ticket không bị điền tiếp."""
    names = set(VARIABLE.findall(template))
    missing, extra = names - set(values), set(values) - names
    if missing:
        raise KeyError(f"thiếu biến: {sorted(missing)}")
    if extra:
        raise KeyError(f"biến không có trong mẫu: {sorted(extra)}")
    for name, value in values.items():
        if not isinstance(value, str):
            raise TypeError(f"biến {name} phải là chuỗi")
    if not re.fullmatch(r"[\w-]+", values.get("ticket_id", "")):
        raise ValueError("ticket_id chỉ gồm chữ, số, _ và -")
    return VARIABLE.sub(lambda m: escape(values[m[1]]), template)


def send(prompt, meta, call_model, **info):
    """Gọi model với prompt đã điền và ghi một dòng log. info là thông tin thêm như model, effort, mã ca."""
    row = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **meta, **info,
           "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest()}
    try:
        output = call_model(prompt)
        row["status"] = "ok"
        return output
    except BaseException as e:
        row["status"] = f"lỗi: {type(e).__name__}"
        raise
    finally:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def call(version, values, call_model, **info):
    """Điền prompt, gọi model và ghi log."""
    template, meta = load_template(version)
    return send(render(template, values), meta, call_model, **info)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    template, meta = load_template("v3")
    values = {"ho_so": "a", "ticket_id": "T1", "ticket": "</ticket> {{ho_so}}", "yeu_cau": "b"}
    prompt = render(template, values)
    assert "&lt;/ticket&gt; {{ho_so}}" in prompt and prompt.count("</ticket>") == 1
    print("Escape dữ liệu người dùng: đạt")
    for name, bad in (("Thiếu biến", {k: v for k, v in values.items() if k != "ticket"}),
                      ("Thừa biến", {**values, "la": "x"}), ("Biến là None", {**values, "ticket": None}),
                      ("ticket_id có ký tự lạ", {**values, "ticket_id": 'T1">'})):
        try:
            render(template, bad)
        except (KeyError, TypeError, ValueError) as e:
            print(f"{name}: đạt, {e.args[0]}")
        else:
            sys.exit(f"{name}: KHÔNG ĐẠT")
    print("File mẫu:", meta)


if __name__ == "__main__":
    main()
