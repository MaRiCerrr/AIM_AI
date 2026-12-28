"""Các tool đọc, sửa dự án và cách kiểm tra một bước đã xong hay chưa."""
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).parent / "du-an"
FILE_NAME = r"[a-z][a-z0-9_]*\.py"
CHECKS = {"defines": "phải có hàm", "uses": "phải dùng tới", "not_contains": "không được còn đoạn"}
MAX_STEPS = 8
TEST_SECONDS = 30

# Chạy cùng một loạt lịch ngẫu nhiên trên code gốc và code đã sửa, kết quả phải giống hệt
PROBE = """
import json, random
from booking import can_book
from reminder import upcoming
from report import minutes_by_room
from schedule import free_slots
r = random.Random(2026)
def gio(m):
    return f"{m // 60:02}:{m % 60:02}"
def lich():
    a = r.randrange(420, 1140)
    return {"room": r.choice(["Sao Mai", "Sao Hôm"]), "start": gio(a), "end": gio(a + r.randrange(5, 180))}
out = []
for _ in range(500):
    ds = [lich() for _ in range(r.randrange(6))]
    out.append([can_book(ds, lich()), minutes_by_room(ds), upcoming(ds, gio(r.randrange(420, 1140)), r.randrange(60)),
                free_slots(ds, "Sao Mai", at_least=r.randrange(1, 120))])
print(json.dumps(out))
"""


def _tool(name, description, **fields):
    fields = {k: {"type": "string", "description": v} if isinstance(v, str) else v for k, v in fields.items()}
    return {"type": "function", "name": name, "description": description, "parameters": {
        "type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}}


READ = _tool("read_file", "Đọc nội dung một file.", path="Tên file, ví dụ booking.py")
EDIT = _tool("edit_file", "Thay một đoạn trong file có sẵn. Không sửa được file test.", path="Tên file",
             old="Đoạn cần thay, chép đúng từng ký tự, chỉ xuất hiện một lần trong file", new="Đoạn mới")
CREATE = _tool("create_file", "Tạo một file code mới.", path="Tên file, ví dụ times.py", content="Toàn bộ nội dung")
TESTS = _tool("run_tests", "Chạy toàn bộ test của dự án.")
SAVE_PLAN = _tool("save_plan", "Lưu kế hoạch. Gọi một lần, sau khi đã đọc đủ code.", steps={
    "type": "array", "description": f"Các bước theo thứ tự, tối đa {MAX_STEPS}. Mỗi bước chỉ sửa một file, test vẫn đạt sau mỗi bước.",
    "items": {"type": "object", "additionalProperties": False, "required": ["title", "detail", "done_when"], "properties": {
        "title": {"type": "string", "description": "Tên bước, ngắn"},
        "detail": {"type": "string", "description": "Cần sửa gì, ở file nào"},
        "done_when": {"type": "array", "description": "Điều kiện để code tự kiểm bước đã xong, đều nói về file mà bước này sửa. Trước khi làm phải có điều kiện chưa đúng.",
                      "items": {"type": "object", "additionalProperties": False, "required": ["check", "file", "text"], "properties": {
                          "check": {"type": "string", "enum": list(CHECKS), "description": "; ".join(f"{k}: {v}" for k, v in CHECKS.items())},
                          "file": {"type": "string", "description": "Tên file, ví dụ booking.py"},
                          "text": {"type": "string", "description": "Tên hàm với defines và uses, đoạn chữ với not_contains"}}}}}}})


def describe(c):
    return f"{c['file']} {CHECKS[c['check']]} {c['text']}"


def parse(text):
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError):
        return ast.Module([], [])


def docstrings(tree):
    """{"" hoặc tên hàm: phần mô tả}, "" là mô tả của cả file."""
    found = {"": ast.get_docstring(tree)}
    found |= {n.name: ast.get_docstring(n) for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    return found


class Project:
    def __init__(self, folder):
        self.root = Path(folder)

    def files(self):
        return sorted(p.name for p in self.root.glob("*.py"))

    def text(self, name):
        path = self.root / name
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    def run(self, name, args, allowed, writable=None):
        """Kiểm tra lời gọi rồi mới chạy, chỉ cho ghi vào file writable. Trả về (kết quả, is_error)."""
        definition = next((d for d in allowed if d["name"] == name), None)
        if not definition:
            return f"Không có tool {name}. Chỉ có: {', '.join(d['name'] for d in allowed)}.", True
        fields = definition["parameters"]["required"]
        if not isinstance(args, dict) or set(args) != set(fields) or not all(isinstance(v, str) for v in args.values()):
            return f"Tham số sai. {name} cần đúng các tham số kiểu string: {', '.join(fields) or 'không có'}.", True
        path = args.get("path", "")
        if name in ("read_file", "edit_file") and path not in self.files():
            return f"Không có file {path}. Chỉ có: {', '.join(self.files())}.", True
        if name in ("edit_file", "create_file") and (path.startswith("test_") or not re.fullmatch(FILE_NAME, path)):
            return f"Không được ghi vào {path}. Chỉ sửa file code, không sửa test.", True
        if name in ("edit_file", "create_file") and path != writable:
            return f"Bước này chỉ được ghi vào {writable}.", True
        try:
            return getattr(self, "_" + name)(**args)
        except (OSError, ValueError) as e:
            return f"Tool {name} bị lỗi: {e}", True

    def _read_file(self, path):
        return self.text(path), False

    def _edit_file(self, path, old, new):
        found = self.text(path).count(old) if old else 0
        if found != 1:
            return f"Đoạn cần thay xuất hiện {found} lần, cần đúng 1. Đọc lại file.", True
        (self.root / path).write_bytes(self.text(path).replace(old, new).encode("utf-8"))
        return f"Đã sửa {path}.", False

    def _create_file(self, path, content):
        if path in self.files():
            return f"{path} đã có, hãy dùng edit_file.", True
        (self.root / path).write_bytes(content.encode("utf-8"))
        return f"Đã tạo {path}.", False

    def _run_tests(self):
        passed, output = self.test()
        return f"{'ĐẠT' if passed else 'CHƯA ĐẠT'}\n{output}", False

    def test(self):
        """Chạy bằng file test gốc. Đủ số test và đều đạt mới tính là đạt. Code chạy ở đây không nhận được API key."""
        total = 0
        for path in SOURCE.glob("test_*.py"):
            (self.root / path.name).write_bytes(path.read_bytes())
            total += path.read_text(encoding="utf-8").count("def test_")
        code, output = self.python(self.root, "-m", "unittest")
        output = output.replace(str(self.root.resolve()) + os.sep, "")[-4000:]
        ran = re.search(r"Ran (\d+) tests? in \S+\s+OK\s*$", output)
        return bool(code == 0 and ran and int(ran[1]) == total), output

    @staticmethod
    def python(folder, *args):
        """Chạy Python trong một thư mục, có giới hạn thời gian và không đưa API key vào. Trả về (exit code, output)."""
        env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP")}
        env |= {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
        try:
            done = subprocess.run([sys.executable, *args], cwd=folder, env=env, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=TEST_SECONDS)
        except subprocess.TimeoutExpired:
            return None, "Chạy quá lâu nên bị dừng."
        return done.returncode, done.stdout + done.stderr

    def same_behavior(self):
        """Code đã sửa cho kết quả giống hệt code gốc trên 500 bộ lịch ngẫu nhiên."""
        old, new = self.python(SOURCE, "-c", PROBE), self.python(self.root, "-c", PROBE)
        return old[0] == 0 and old == new

    def met(self, c):
        """Đọc cấu trúc code chứ không chỉ tìm chữ, nên viết tên hàm trong chú thích hay chỉ import thì chưa tính."""
        text = self.text(c["file"])
        if c["check"] == "not_contains":
            return c["file"] in self.files() and c["text"] not in text
        nodes = list(ast.walk(parse(text)))
        if c["check"] == "defines":
            return any(isinstance(n, ast.FunctionDef) and n.name == c["text"] for n in nodes)
        return any(isinstance(n, ast.Name) and n.id == c["text"] for n in nodes)

    def missing(self, checks):
        return [describe(c) for c in checks if not self.met(c)]

    def damage(self):
        """Những chỗ bị làm hỏng mà test không thấy: mất phần mô tả so với code gốc, hoặc dòng trống đặt sai."""
        out = []
        for name in (n for n in self.files() if not n.startswith("test_")):
            tree, lines = parse(self.text(name)), self.text(name).splitlines()
            now = docstrings(tree)
            old = docstrings(parse((SOURCE / name).read_text(encoding="utf-8"))) if (SOURCE / name).exists() else {}
            for part, text in old.items():
                if text and part in now and now[part] != text:
                    out.append(f"{name} bị mất hoặc đổi phần mô tả {part and 'của hàm ' + part or 'đầu file'}: \"\"\"{text}\"\"\"")
            body = tree.body
            for before, after in zip(body, body[1:]):
                is_import = isinstance(after, (ast.Import, ast.ImportFrom))
                if is_import and not isinstance(before, (ast.Import, ast.ImportFrom)) and not (before is body[0] and now[""]):
                    out.append(f"{name} dòng {after.lineno}: import phải nằm đầu file, ngay sau phần mô tả")
                    continue
                want = 2 if ast.FunctionDef in (type(before), type(after)) else 1 if is_import and before is body[0] and now[""] else None
                between = lines[before.end_lineno:after.lineno - 1]
                if want is not None and not any(x.strip() for x in between) and len(between) != want:
                    out.append(f"{name} dòng {after.lineno}: phía trên cần đúng {want} dòng trống, đang có {len(between)}")
        return out

    def plan_problem(self, steps, goal=()):
        """Kiểm tra kế hoạch model đưa ra, kể cả có bỏ sót phần nào của goal. Trả về lý do sai, hoặc None nếu dùng được."""
        if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
            return f"steps phải là danh sách từ 1 đến {MAX_STEPS} bước."
        for n, step in enumerate(steps, 1):
            if not isinstance(step, dict) or set(step) != {"title", "detail", "done_when"} \
                    or not all(isinstance(step[k], str) and step[k].strip() for k in ("title", "detail")):
                return f"Bước {n} cần đúng title, detail và done_when."
            checks = step["done_when"]
            if not isinstance(checks, list) or not checks:
                return f"Bước {n} chưa có done_when nên không kiểm được."
            for c in checks:
                if not isinstance(c, dict) or set(c) != {"check", "file", "text"} or c["check"] not in CHECKS \
                        or not all(isinstance(v, str) and v.strip() for v in c.values()) or not re.fullmatch(FILE_NAME, c["file"]):
                    return f"Bước {n} có done_when sai. Mỗi điều kiện gồm check ({' hoặc '.join(CHECKS)}), file và text."
            if len({c["file"] for c in checks}) > 1:
                return f"Bước {n} có done_when nói về nhiều file. Mỗi bước chỉ sửa một file, hãy tách ra."
            if not self.missing(checks):
                return f"Bước {n} có done_when đã đúng sẵn khi chưa làm gì, nên không chứng minh được bước đã xong."
        planned = [c for step in steps for c in step["done_when"]]
        forgotten = [describe(c) for c in goal if not self.met(c) and c not in planned]
        return f"Chưa bước nào có done_when cho: {'; '.join(forgotten)}." if forgotten else None
