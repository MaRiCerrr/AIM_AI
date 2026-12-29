"""Chạy các đoạn kiểm do agent viết, trong tiến trình riêng: python -I doan_kiem.py <thư mục dự án>, nhận JSON từ stdin.

Đoạn kiểm chỉ được đọc bản sao tạm của dự án. Ghi file, mở mạng, chạy chương trình khác hay đọc chỗ khác đều bị chặn."""
import contextlib
import io
import json
import os
import sys
import traceback

BLOCKED = ("subprocess.", "socket.", "ctypes.", "winreg.", "shutil.", "tempfile.", "_winapi.", "os.system", "os.exec", "os.spawn", "os.posix_spawn",
           "os.startfile", "os.fork", "os.kill", "os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.link", "os.symlink", "os.chmod", "os.truncate", "os.utime")
WRITE = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def guard(root):
    allowed = [os.path.normcase(os.path.realpath(p)) + os.sep for p in (root, sys.prefix, sys.base_prefix)]

    def hook(event, args):
        if event.startswith(BLOCKED):
            raise PermissionError(f"đoạn kiểm không được dùng {event}")
        if event in ("open", "os.listdir", "os.scandir") and args and isinstance(args[0], (str, bytes, os.PathLike)):
            path = os.path.normcase(os.path.realpath(os.fsdecode(args[0]))) + os.sep
            if not any(path.startswith(a) for a in allowed):
                raise PermissionError("đoạn kiểm chỉ được đọc file của dự án")
            if event == "open" and (set(args[1] or "") & set("wax+") or (args[2] or 0) & WRITE):
                raise PermissionError("đoạn kiểm không được ghi file")

    sys.addaudithook(hook)


def run(code, root):
    """ok: đạt. failed: assert sai hoặc code dự án báo lỗi. invalid: chính đoạn kiểm bị lỗi."""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(code, "đoạn kiểm", "exec"), {"__name__": "doan_kiem_tam"})
        return "ok", ""
    except AssertionError as e:
        return "failed", str(e) or "assert sai"
    except BaseException as e:
        frames = traceback.extract_tb(e.__traceback__)
        in_project = bool(frames) and os.path.isabs(frames[-1].filename) and os.path.normcase(os.path.realpath(frames[-1].filename)).startswith(os.path.normcase(os.path.realpath(root)) + os.sep)
        return "failed" if in_project and not isinstance(e, PermissionError) else "invalid", f"{type(e).__name__}: {e}"


if __name__ == "__main__":
    folder = sys.argv[1]
    codes = json.loads(sys.stdin.buffer.read())
    out = sys.stdout.buffer
    os.chdir(folder)
    sys.path.insert(0, folder)
    guard(folder)
    for code in codes:
        out.write(json.dumps(run(code, folder)).encode() + b"\n")
        out.flush()
