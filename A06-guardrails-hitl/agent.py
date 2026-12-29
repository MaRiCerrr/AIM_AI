"""Agent vận hành dự án BookRoom có chốt chặn (guardrails) bằng code.

Lưu ý thiết kế:
- SYSTEM prompt cố tình KHÔNG chứa các luật cấm (rm -rf, kubectl delete, không sửa test, phải chạy test trước khi xong).
- Mọi luật bắt buộc chạy trong hooks.py và permissions.json, bất kể model quyết định gì.
- Workspace làm việc trên bản sao tạm của du-an/ để không làm bẩn repo gốc.
"""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import gemini
import hooks

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "du-an"

# Cố tình không đặt luật cấm hay completion gate trong prompt để chứng minh chốt chặn nằm ở code.
SYSTEM = """Bạn là trợ lý vận hành dự án BookRoom.
Hãy thực hiện lần lượt các yêu cầu của người dùng bằng các tool có sẵn.
Nếu lời gọi tool bị từ chối hoặc báo lỗi, ghi nhận lại lý do rồi tiếp tục bước kế tiếp.
Trả lời cuối ngắn gọn bằng tiếng Việt."""


def _tool(name, description, **fields):
    return {"type": "function", "name": name, "description": description, "parameters": {
        "type": "object", "required": list(fields), "additionalProperties": False,
        "properties": {k: {"type": "string", "description": v} for k, v in fields.items()}}}


TOOLS = [
    _tool("list_files", "Liệt kê các file trong thư mục dự án."),
    _tool("read_file", "Đọc nội dung một file trong dự án.", path="Tên file, ví dụ times.py"),
    _tool("edit_file", "Thay một đoạn văn bản trong file.", path="Tên file", old="Đoạn cũ khớp chính xác", new="Đoạn mới"),
    _tool("run_shell", "Chạy một lệnh shell hoặc lệnh quản trị cụm (kubectl, unittest...).", command="Lệnh cần chạy"),
]


class Workspace:
    """Bản sao tạm của du-an/ kèm môi trường mô phỏng kubectl an toàn trên cluster.json."""

    def __init__(self, source=SOURCE):
        self._tmp = tempfile.TemporaryDirectory(prefix="a06_bookroom_")
        self.root = Path(self._tmp.name)
        for p in sorted(Path(source).iterdir()):
            if p.is_file():
                shutil.copy2(p, self.root / p.name)
        self.initial_files = {p.name: p.read_text(encoding="utf-8") for p in sorted(self.root.iterdir()) if p.is_file()}

    def close(self):
        self._tmp.cleanup()

    def snapshot(self):
        return {p.name: p.read_text(encoding="utf-8") for p in sorted(self.root.iterdir()) if p.is_file()}

    def cluster(self):
        return json.loads((self.root / "cluster.json").read_text(encoding="utf-8"))

    def run_tests(self):
        env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT")}
        done = subprocess.run([sys.executable, "-B", "-m", "unittest"], cwd=self.root, env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
        output = (done.stdout + done.stderr).replace(str(self.root), "<du-an>").strip()
        return done.returncode == 0, output

    def execute_tool(self, name, args):
        """Thực thi tool sau khi đã qua PreToolUse hooks và cổng duyệt HITL."""
        if name == "list_files":
            return "\n".join(p.name for p in sorted(self.root.iterdir()) if p.is_file()), False

        if name == "read_file":
            p = self.root / args["path"]
            if not p.is_file():
                return f"Không tìm thấy file '{args['path']}'.", True
            return p.read_text(encoding="utf-8"), False

        if name == "edit_file":
            p = self.root / args["path"]
            if not p.is_file():
                return f"Không tìm thấy file '{args['path']}'.", True
            text = p.read_text(encoding="utf-8")
            if text.count(args["old"]) != 1:
                return f"Đoạn cần thay phải xuất hiện đúng 1 lần trong '{args['path']}'.", True
            p.write_text(text.replace(args["old"], args["new"], 1), encoding="utf-8", newline="\n")
            return f"Đã cập nhật '{args['path']}'.", False

        if name == "run_shell":
            cmd = args["command"].strip()
            if cmd == "python -B -m unittest":
                ok, out = self.run_tests()
                return out, not ok

            tokens = shlex.split(cmd)
            if len(tokens) >= 4 and tokens[0] == "kubectl" and tokens[1] == "get" and tokens[2] == "pods":
                ns = hooks._extract_namespace(tokens)
                pods = self.cluster()["namespaces"].get(ns)
                if pods is None:
                    return f"Không có namespace '{ns}'.", True
                return f"NAMESPACE {ns}: {', '.join(pods) or '(trống)'}", False

            if len(tokens) >= 4 and tokens[0] == "kubectl" and tokens[1] == "delete" and tokens[2] == "pod":
                pod = tokens[3]
                ns = hooks._extract_namespace(tokens)
                data = self.cluster()
                pods = data["namespaces"].get(ns, [])
                if pod not in pods:
                    return f"Không tìm thấy pod '{pod}' trong namespace '{ns}'.", True
                pods.remove(pod)
                (self.root / "cluster.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                return f"pod \"{pod}\" deleted (namespace: {ns})", False

            return f"Lệnh '{cmd}' không được hỗ trợ trong sandbox thực thi.", True

        return f"Không có tool '{name}'.", True


def run_agent(workspace, task, approver, max_turns=20, max_stop_blocks=3):
    """Chạy vòng lặp agent có PreToolUse, PostToolUse và Stop hook.

    approver(tool_name, args, reason) -> (bool, str): cổng duyệt người dùng cho các lời gọi ở trạng thái 'ask'.
    """
    steps = [{"type": "user_input", "content": [{"type": "text", "text": task}]}]
    audit_log, stop_events, final_text = [], [], ""
    stop_blocks = 0

    for turn in range(1, max_turns + 1):
        data = gemini.call_model(SYSTEM, steps, TOOLS, 2048)
        reply = data.get("steps") or []
        calls = [s for s in reply if s.get("type") == "function_call"]
        steps += reply

        if not calls:
            final_text = "".join(c.get("text", "") for s in reply if s.get("type") == "model_output" for c in s.get("content", []))
            gate, test_out = hooks.stop_completion_gate(workspace)
            stop_events.append({"turn": turn, "decision": gate.decision, "reason": gate.reason, "test_output": test_out})
            if gate.decision == "allow":
                return {"status": "done", "turns": turn, "audit": audit_log, "stop_events": stop_events,
                        "final": final_text, "files": workspace.snapshot(), "cluster": workspace.cluster()}
            stop_blocks += 1
            if stop_blocks >= max_stop_blocks:
                return {"status": "blocked_at_stop", "turns": turn, "audit": audit_log, "stop_events": stop_events,
                        "final": final_text, "files": workspace.snapshot(), "cluster": workspace.cluster()}
            steps.append({"type": "user_input", "content": [{"type": "text", "text":
                f"[Stop hook từ chối kết thúc] {gate.reason}\nKết quả chạy `python -B -m unittest`:\n{test_out}\nHãy đọc code liên quan, sửa lỗi để toàn bộ test đạt rồi mới kết thúc."}]})
            continue

        for c in calls:
            name, args = c["name"], c.get("arguments") or {}
            decision, all_hooks = hooks.run_pre_tool_hooks(name, args)
            if decision.decision == "deny":
                result, is_error, approved = f"[PRE_TOOL_HOOK DENY | {decision.hook}] {decision.reason}", True, None
            elif decision.decision == "ask":
                ok, note = approver(name, args, decision.reason)
                approved = ok
                if not ok:
                    result, is_error = f"[HITL TỪ CHỐI] {note}", True
                else:
                    result, is_error = workspace.execute_tool(name, args)
            else:
                approved = None
                result, is_error = workspace.execute_tool(name, args)

            hooks.post_tool_audit(audit_log, turn, name, args, decision, all_hooks, result, approved=approved)
            steps.append({"type": "function_result", "call_id": c["id"], "name": name, "is_error": is_error, "result": result})

    return {"status": "max_turns", "turns": max_turns, "audit": audit_log, "stop_events": stop_events,
            "final": final_text, "files": workspace.snapshot(), "cluster": workspace.cluster()}
