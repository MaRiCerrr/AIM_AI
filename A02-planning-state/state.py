"""Kế hoạch và tiến độ của agent, lưu ra file để lần chạy sau làm tiếp được.

chay/state.json      kế hoạch, trạng thái từng bước, số lần gọi model và token đã dùng
chay/du-an/          dự án đang được sửa
chay/diem-luu/<n>/   bản sao dự án sau mỗi bước đã xong
chay/thong-bao.jsonl tin team đã nhận
chay/nhat-ky.txt     nhật ký, ghi thêm từng dòng nên bị ngắt vẫn còn
chay.lock            khoá, để không có hai agent cùng làm một việc"""
import json
import os
import shutil
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from team import Team

try:
    import msvcrt
except ImportError:
    import fcntl


@contextmanager
def only_one(folder):
    """Giữ khoá trong lúc chạy, agent thứ hai gặp OSError. Tiến trình bị tắt ngang thì hệ điều hành tự nhả khoá."""
    with Path(folder).with_suffix(".lock").open("a+b") as f:
        f.seek(0)
        if os.name == "nt":
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


CRASH_POINTS = {"dang-sua": "file đã sửa nhưng bước chưa xong", "dang-luu": "đang ghi state.json",
                "chua-bao": "đã lưu bước nhưng chưa báo team",
                "vua-bao": "đã báo team nhưng chưa kịp ghi lại là đã báo"}


class Store:
    def __init__(self, folder, source, crash=None):
        self.crash = crash  # chỗ cần tự tắt ngang để thử, ví dụ "dang-sua:2"
        self.root = Path(folder)
        self.file, self.project = self.root / "state.json", self.root / "du-an"
        self.team, self.journal = Team(self.root / "thong-bao.jsonl"), self.root / "nhat-ky.txt"
        self.resumed = self.file.exists()
        if self.resumed:
            self.data = json.loads(self.file.read_text(encoding="utf-8"))
        else:
            self.data = {"run_id": uuid.uuid4().hex[:8], "status": "running", "reason": "",
                         "model_calls": 0, "tokens": 0, "replans": 0, "replan_why": "", "checkpoint": 0, "steps": []}
            shutil.rmtree(self.root, ignore_errors=True)
            shutil.copytree(source, self._copy(0), ignore=shutil.ignore_patterns("__pycache__"))
        self.restore()
        self.save()

    def _copy(self, number):
        return self.root / "diem-luu" / str(number)

    def crash_here(self, point, step):
        """Tắt ngang tiến trình nếu đây là chỗ cần thử. Không dọn dẹp gì, giống như bị kill."""
        if self.crash == f"{point}:{step['id']}":
            self.log(f"BỊ TẮT NGANG ở bước {step['id']}, {CRASH_POINTS[point]}")
            os._exit(1)

    def save(self, finishing=None):
        """Ghi hẳn ra file tạm rồi mới đổi tên, nên bị ngắt lúc nào thì state.json cũng còn nguyên."""
        draft = self.file.with_suffix(".tmp")
        with draft.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        if finishing:
            self.crash_here("dang-luu", finishing)
        os.replace(draft, self.file)

    def checkpoint(self, step):
        """Chép dự án trước, ghi state sau. Bị ngắt ở giữa thì state vẫn trỏ về điểm lưu cũ."""
        number = self.data["checkpoint"] + 1
        shutil.rmtree(self._copy(number), ignore_errors=True)
        shutil.copytree(self.project, self._copy(number), ignore=shutil.ignore_patterns("__pycache__"))
        for path in self._copy(number).iterdir():
            with path.open("r+b") as f:
                os.fsync(f.fileno())
        step["status"], self.data["checkpoint"] = "done", number
        self.save(finishing=step)

    def restore(self):
        """Đưa dự án về điểm lưu gần nhất, bỏ phần sửa dở."""
        shutil.rmtree(self.project, ignore_errors=True)
        shutil.copytree(self._copy(self.data["checkpoint"]), self.project, dirs_exist_ok=True)

    def notify(self, step):
        """Báo team một bước đã xong. Mã gồm run_id và số bước, nên có gửi lại thì team cũng tự bỏ tin trùng."""
        self.crash_here("chua-bao", step)
        new = self.team.send(f"{self.data['run_id']}:{step['id']}", f"Xong bước {step['id']}: {step['title']}")
        self.crash_here("vua-bao", step)
        step["notified"] = True
        self.save()
        self.log(f"Bước {step['id']}: " + ("đã báo team" if new else "team đã có tin này nên bỏ qua, không bị trùng"))

    def log(self, text):
        line = f"{time.strftime('%H:%M:%S')} {text}"
        print(line, flush=True)
        with self.journal.open("a", encoding="utf-8", errors="replace", newline="\n") as f:
            f.write(line + "\n")
