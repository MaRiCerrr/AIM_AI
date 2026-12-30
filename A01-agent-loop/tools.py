"""Bốn tool của agent. Agent chỉ làm việc trên bản sao dự án, không sửa được file test."""
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).parent / "du-an"
MAX_CHARS = 6000   # kết quả dài hơn thì cắt bớt
TEST_SECONDS = 30  # bộ test chạy lâu hơn thì dừng


def _tool(name, description, optional=None, **fields):
    optional = optional or {}
    props = {k: {"type": "string", "description": v} for k, v in fields.items()}
    props |= optional
    return {"type": "function", "name": name, "description": description, "parameters": {
        "type": "object", "required": list(fields), "additionalProperties": False, "properties": props}}


DEFINITIONS = [
    _tool("list_files", "Liệt kê các file trong dự án. Dùng khi chưa biết tên file."),
    _tool("read_file", "Đọc nội dung một file (tối đa 6000 ký tự mỗi lần). Nếu bị cắt, kết quả báo còn bao nhiêu và cách đọc tiếp bằng offset. Đọc trước khi sửa.",
          optional={"offset": {"type": "integer", "minimum": 0, "description": "Vị trí ký tự bắt đầu đọc (mặc định 0) để đọc tiếp file dài."}},
          path="Tên file, ví dụ booking.py"),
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
        schema = definition["parameters"]
        props, required = schema["properties"], schema["required"]
        if not isinstance(args, dict):
            return f"Tham số sai. {name} cần object JSON.", True
        missing = [k for k in required if k not in args]
        extra = [k for k in args if k not in props]
        if missing or extra:
            return (f"Tham số sai. {name} bắt buộc: {', '.join(required) or 'không có'}; "
                    f"cho phép: {', '.join(props) or 'không có'}."), True
        for k, v in args.items():
            spec = props[k]
            if spec["type"] == "integer":
                if not isinstance(v, int) or isinstance(v, bool) or v < spec.get("minimum", 0):
                    return f"Tham số {k} phải là số nguyên >= {spec.get('minimum', 0)}.", True
            elif not isinstance(v, str):
                return f"Tham số {k} phải là chuỗi.", True
        if "path" in args and args["path"] not in self.files:
            return f"Không có file {args['path']}. Chỉ có: {', '.join(self.files)}.", True
        try:
            return getattr(self, "_" + name)(**args, **({"seconds": seconds} if name == "run_tests" else {}))
        except (OSError, ValueError) as e:  # ví dụ model gửi ký tự hỏng
            return f"Tool {name} bị lỗi: {e}", True

    def _list_files(self):
        return ", ".join(self.files), False

    def _read_file(self, path, offset=0):
        content = self.text(path)
        total = len(content)
        if offset >= total:
            return f"[offset={offset} vượt quá hoặc bằng độ dài file ({total} ký tự).]", False
        end = offset + MAX_CHARS
        chunk = content[offset:end]
        if end < total:
            remaining = total - end
            chunk += f"\n\n[Đã cắt: còn {remaining} ký tự chưa đọc (tổng {total}). Gọi read_file với offset={end} để đọc tiếp.]"
        return chunk, False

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
        """Chạy test bằng file test gốc qua runner riêng ghi kết quả ra file JSON kèm nonce.

        Không tin chuỗi 'Ran X tests... OK' trên stdout vì code được test có thể tự in giả."""
        total = 0
        for path in SOURCE.glob("test_*.py"):
            shutil.copy(path, self.root)
            total += path.read_text(encoding="utf-8").count("def test_")
        nonce = secrets.token_hex(16)
        runner = (
            "import json, sys, unittest\n"
            "out_path, token = sys.argv[1], sys.argv[2]\n"
            "sys.argv = [sys.argv[0]]\n"
            "suite = unittest.defaultTestLoader.discover('.')\n"
            "res = unittest.TextTestRunner(verbosity=1).run(suite)\n"
            "data = {'nonce': token, 'tests_run': res.testsRun, 'failures': len(res.failures), "
            "'errors': len(res.errors), 'skipped': len(res.skipped), 'ok': res.wasSuccessful()}\n"
            "open(out_path, 'w', encoding='utf-8').write(json.dumps(data))\n"
            "sys.exit(0 if res.wasSuccessful() else 1)\n"
        )
        env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP")}
        env |= {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
        with tempfile.TemporaryDirectory() as meta_dir:
            report_path = Path(meta_dir) / "result.json"
            try:
                done = subprocess.run(
                    [sys.executable, "-c", runner, str(report_path), nonce],
                    cwd=self.root, env=env, capture_output=True,
                    text=True, encoding="utf-8", errors="replace",
                    timeout=max(1, min(seconds, TEST_SECONDS)),
                )
            except subprocess.TimeoutExpired:
                return False, "Test chạy quá lâu nên bị dừng, có thể code bị lặp vô hạn."
            output = (done.stdout + done.stderr).replace(str(self.root) + os.sep, "")
            if not report_path.is_file():
                return False, f"Chương trình thoát trước khi runner ghi kết quả test (chưa chạy đủ {total} test).\n{output[-MAX_CHARS:]}"
            try:
                report = json.loads(report_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return False, f"Kết quả test từ runner bị hỏng.\n{output[-MAX_CHARS:]}"
            valid = (
                report.get("nonce") == nonce
                and report.get("ok") is True
                and report.get("tests_run") == total
                and report.get("failures") == 0
                and report.get("errors") == 0
                and report.get("skipped") == 0
                and done.returncode == 0
            )
            if done.returncode == 0 and not valid:
                return False, f"Không đủ {total} test đạt theo báo cáo của runner.\n{output[-MAX_CHARS:]}"
            return valid, output[-MAX_CHARS:]


def key_of(name, args, state):
    """Hai lời gọi giống nhau khi cùng tool, cùng tham số và dự án chưa đổi gì."""
    return json.dumps([name, args, state], sort_keys=True, ensure_ascii=False)
