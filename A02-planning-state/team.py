"""Kênh thông báo của team. Bản giả, ghi tin ra file, nhưng nhận mã chống trùng như dịch vụ thật.

Bên gửi có thể bị tắt ngay sau khi gửi, chưa kịp ghi là đã gửi. Chạy tiếp thì nó gửi lại, nên bên nhận phải tự bỏ tin trùng."""
import json
from pathlib import Path


class Team:
    def __init__(self, file):
        self.file = Path(file)

    def messages(self):
        out = []
        for line in self.file.read_text(encoding="utf-8").splitlines() if self.file.exists() else []:
            try:
                out.append(json.loads(line))
            except ValueError:  # dòng ghi dở vì bị tắt, coi như chưa nhận
                pass
        return out

    def send(self, key, text):
        """Trả về True nếu là tin mới, False nếu mã này đã nhận rồi."""
        if any(m["key"] == key for m in self.messages()):
            return False
        broken = self.file.exists() and self.file.read_bytes()[-1:] not in (b"", b"\n")
        with self.file.open("a", encoding="utf-8", newline="\n") as f:
            f.write(("\n" if broken else "") + json.dumps({"key": key, "text": text}, ensure_ascii=False) + "\n")
        return True
