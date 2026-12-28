"""Bốn tool của agent. Agent chỉ làm việc trên bản sao dự án, không sửa được file test."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).parent / "du-an"
MAX_CHARS = 6000   # kết quả dài hơn thì cắt bớt
TEST_SECONDS = 30  # bộ test chạy lâu hơn thì dừng


def _tool(name, description, **fields):
    return {"type": "function", "name": name, "description": description, "parameters": {
        "type": "object", "required": list(fields), "additionalProperties": False,
        "properties": {k: {"type": "string", "description": v} for k, v in fields.items()}}}


DEFINITIONS = [
    _tool("list_files", "Liệt kê các file trong dự án. Dùng khi chưa biết tên file."),
    _tool("read_file", "Đọc nội dung một file. Đọc trước khi sửa.", path="Tên file, ví dụ booking.py"),
    _tool("edit_file", "Thay một đoạn trong file code. Không sửa được file test.",
          path="Tên file, ví dụ booking.py",
          old="Đoạn cần thay, chép đúng từng ký tự, chỉ xuất hiện một lần trong file",
          new="Đoạn mới"),
    _tool("run_tests", "Chạy toàn bộ test giống CI. Trả về đạt hay chưa và output. Dùng sau khi sửa code."),
]


class Workspace:
    """Bản sao của dự án mà agent được phép đọc và sửa."""

    def __init__(self, folder):
        self.root = Path(folder).resolve() / "du-an"
        shutil.copytree(SOURCE, self.root, ignore=shutil.ignore_patterns("__pycache__"))
        self.files = sorted(p.name for p in self.root.iterdir())

    def text(self, name):
        """Nội dung một file. Code model viết có thể lỡ xoá file khi chạy test, khi đó coi như file rỗng."""
        path = self.root / name
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    def state(self):
        """Nội dung mọi file, để biết dự án có thay đổi hay không."""
        return {name: self.text(name) for name in self.files}

    def changed(self):
        return [n for n, text in self.state().items() if text != (SOURCE / n).read_text(encoding="utf-8")]

    def run(self, name, args, seconds=TEST_SECONDS):
        """Kiểm tra lời gọi rồi mới chạy. Trả về (kết quả, is_error)."""
        definition = next((d for d in DEFINITIONS if d["name"] == name), None)
        if not definition:
            return f"Không có tool {name}. Chỉ có: {', '.join(d['name'] for d in DEFINITIONS)}.", True
        fields = definition["parameters"]["required"]
        if not isinstance(args, dict) or set(args) != set(fields) or not all(isinstance(v, str) for v in args.values()):
            return f"Tham số sai. {name} cần đúng các tham số kiểu string: {', '.join(fields) or 'không có'}.", True
        if "path" in args and args["path"] not in self.files:
            return f"Không có file {args['path']}. Chỉ có: {', '.join(self.files)}.", True
        try:
            return getattr(self, "_" + name)(**args, **({"seconds": seconds} if name == "run_tests" else {}))
        except (OSError, ValueError) as e:  # ví dụ model gửi ký tự hỏng
            return f"Tool {name} bị lỗi: {e}", True

    def _list_files(self):
        return ", ".join(self.files), False

    def _read_file(self, path):
        return self.text(path)[:MAX_CHARS], False

    def _edit_file(self, path, old, new):
        if not path.endswith(".py") or path.startswith("test_"):
            return f"Không được sửa {path}. Hãy sửa code để test đạt.", True
        text = self.text(path)
        if not old or text.count(old) != 1:
            return f"Đoạn cần thay xuất hiện {text.count(old) if old else 0} lần, cần đúng 1. Đọc lại file.", True
        (self.root / path).write_bytes(text.replace(old, new).encode("utf-8"))  # ký tự hỏng thì báo lỗi trước khi ghi
        return f"Đã sửa {path}.", False

    def _run_tests(self, seconds):
        passed, output = self.test(seconds)
        return f"{'ĐẠT' if passed else 'CHƯA ĐẠT'}\n{output}", False

    def test(self, seconds=TEST_SECONDS):
        """Chạy test bằng file test gốc, đủ số test và đều đạt mới tính là đạt. Code chạy ở đây không nhận được API key."""
        total = 0
        for path in SOURCE.glob("test_*.py"):
            shutil.copy(path, self.root)
            total += path.read_text(encoding="utf-8").count("def test_")
        env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP")}
        env |= {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
        try:
            done = subprocess.run([sys.executable, "-m", "unittest"], cwd=self.root, env=env, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=max(1, min(seconds, TEST_SECONDS)))
        except subprocess.TimeoutExpired:
            return False, "Test chạy quá lâu nên bị dừng, có thể code bị lặp vô hạn."
        output = (done.stdout + done.stderr).replace(str(self.root) + os.sep, "")
        ran = re.search(r"Ran (\d+) tests? in \S+\s+OK\s*$", output)
        if done.returncode == 0 and not (ran and int(ran[1]) == total):
            return False, f"Chương trình thoát mà chưa chạy đủ {total} test.\n{output[-MAX_CHARS:]}"
        return done.returncode == 0, output[-MAX_CHARS:]


def key_of(name, args, state):
    """Hai lời gọi giống nhau khi cùng tool, cùng tham số và dự án chưa đổi gì."""
    return json.dumps([name, args, state], sort_keys=True, ensure_ascii=False)
