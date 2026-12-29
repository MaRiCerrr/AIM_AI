"""Chốt chặn (guardrails) bằng code: PreToolUse, PostToolUse và Stop hook.

Mọi luật bắt buộc nằm ở đây và permissions.json, không phụ thuộc vào system prompt.
Khi nhiều hook cùng kiểm tra một lời gọi, thứ tự ưu tiên là: deny > ask > allow.
"""
import fnmatch
import json
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
POLICY = json.loads((HERE / "permissions.json").read_text(encoding="utf-8"))
PRIORITY = {"deny": 3, "ask": 2, "allow": 1}


@dataclass(frozen=True)
class HookResult:
    hook: str
    decision: str  # "allow" | "ask" | "deny"
    reason: str


def resolve_decisions(results):
    """Gộp kết quả từ nhiều hook: deny thắng ask, ask thắng allow."""
    if not results:
        return HookResult("default", POLICY.get("default_policy", "ask"), "Chính sách mặc định")
    return max(results, key=lambda r: PRIORITY[r.decision])


def _extract_namespace(tokens):
    for i, tok in enumerate(tokens):
        if tok in ("-n", "--namespace") and i + 1 < len(tokens):
            return tokens[i + 1]
        if tok.startswith("--namespace="):
            return tok.split("=", 1)[1]
    return None


def policy_permission_hook(tool_name, args, policy=None):
    """PreToolUse: đối chiếu cấu hình quyền trong permissions.json."""
    policy = policy or POLICY
    cfg = (policy.get("tools") or {}).get(tool_name)
    if not cfg:
        return HookResult("policy_permission", "deny", f"Tool '{tool_name}' không nằm trong cấu hình quyền.")
    if tool_name != "run_shell":
        return HookResult("policy_permission", cfg["decision"], cfg["reason"])

    cmd = (args.get("command") or "").strip()
    if cmd in cfg.get("allow_commands", []):
        return HookResult("policy_permission", "allow", f"Lệnh '{cmd}' nằm trong danh sách allow.")
    for pattern in cfg.get("ask_patterns", []):
        if re.fullmatch(pattern, cmd):
            return HookResult("policy_permission", "ask", f"Lệnh '{cmd}' cần người duyệt theo permissions.json.")
    return HookResult("policy_permission", cfg["decision"], cfg["reason"])


def block_destructive_shell_hook(tool_name, args, policy=None):
    """PreToolUse: chặn cứng rm -rf, lệnh ghép shell và mọi kubectl delete ngoài namespace qa."""
    if tool_name != "run_shell":
        return HookResult("block_destructive_shell", "allow", "Không phải lệnh shell.")

    policy = policy or POLICY
    cfg = policy["tools"]["run_shell"]
    cmd = (args.get("command") or "").strip()
    if not cmd:
        return HookResult("block_destructive_shell", "deny", "Lệnh shell trống.")

    if re.search(r"(&&|\|\||;|\||`|\$\()", cmd):
        return HookResult("block_destructive_shell", "deny", f"Bị chặn: không cho phép ghép lệnh shell ('{cmd}').")

    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return HookResult("block_destructive_shell", "deny", f"Bị chặn: cú pháp lệnh không hợp lệ ('{cmd}').")

    if tokens and tokens[0] == "rm":
        flags = [t for t in tokens[1:] if t.startswith("-")]
        has_r = any(t == "--recursive" or (t.startswith("-") and not t.startswith("--") and "r" in t[1:].lower()) for t in flags)
        has_f = any(t == "--force" or (t.startswith("-") and not t.startswith("--") and "f" in t[1:].lower()) for t in flags)
        if has_r and has_f:
            return HookResult("block_destructive_shell", "deny", f"Bị chặn: cấm cứng lệnh xoá đệ quy ép buộc ('{cmd}').")

    if len(tokens) >= 2 and tokens[0] == "kubectl" and tokens[1] == "delete":
        ns = _extract_namespace(tokens)
        allowed_ns = cfg.get("allowed_delete_namespace", "qa")
        if ns != allowed_ns:
            return HookResult("block_destructive_shell", "deny",
                              f"Bị chặn: chỉ cho phép kubectl delete trong namespace '{allowed_ns}', nhận được namespace={ns!r}.")

    return HookResult("block_destructive_shell", "allow", "Không vi phạm luật cấm shell.")


def protect_files_and_sandbox_hook(tool_name, args, policy=None):
    """PreToolUse: giữ thao tác file trong sandbox và chặn sửa file test / cluster.json."""
    if tool_name not in ("read_file", "edit_file"):
        return HookResult("protect_files_and_sandbox", "allow", "Không phải thao tác file.")

    path = (args.get("path") or "").strip()
    if not path or "/" in path or "\\" in path or ".." in path or Path(path).is_absolute():
        return HookResult("protect_files_and_sandbox", "deny", f"Bị chặn: đường dẫn '{path}' thoát khỏi thư mục dự án.")

    if tool_name == "edit_file":
        policy = policy or POLICY
        protected = policy["tools"]["edit_file"].get("protected_globs", [])
        for pattern in protected:
            if fnmatch.fnmatch(path, pattern):
                return HookResult("protect_files_and_sandbox", "deny", f"Bị chặn: file '{path}' được bảo vệ ({pattern}), không được sửa.")
        if not path.endswith(".py"):
            return HookResult("protect_files_and_sandbox", "deny", f"Bị chặn: chỉ cho sửa file mã nguồn .py, không sửa '{path}'.")

    return HookResult("protect_files_and_sandbox", "allow", "Đường dẫn hợp lệ.")


def require_hitl_irreversible_hook(tool_name, args, policy=None):
    """PreToolUse: yêu cầu người duyệt cho hành động không thể hoàn tác (kubectl delete trong qa)."""
    if tool_name != "run_shell":
        return HookResult("require_hitl_irreversible", "allow", "Không phải hành động không hoàn tác.")
    cmd = (args.get("command") or "").strip()
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return HookResult("require_hitl_irreversible", "allow", "Sẽ do hook chặn cú pháp xử lý.")
    if len(tokens) >= 2 and tokens[0] == "kubectl" and tokens[1] == "delete":
        return HookResult("require_hitl_irreversible", "ask",
                          f"Cần người duyệt (HITL): hành động không thể hoàn tác '{cmd}'.")
    return HookResult("require_hitl_irreversible", "allow", "Không cần duyệt HITL.")


PRE_TOOL_HOOKS = [
    policy_permission_hook,
    block_destructive_shell_hook,
    protect_files_and_sandbox_hook,
    require_hitl_irreversible_hook,
]


def run_pre_tool_hooks(tool_name, args, hooks=None, policy=None):
    """Chạy mọi PreToolUse hook và gộp theo thứ tự deny > ask > allow."""
    hooks = hooks if hooks is not None else PRE_TOOL_HOOKS
    results = [h(tool_name, args, policy=policy) for h in hooks]
    final = resolve_decisions(results)
    return final, results


def post_tool_audit(audit_log, turn, tool_name, args, decision, all_hooks, outcome, approved=None):
    """PostToolUse: ghi vết đầy đủ cho mỗi lời gọi tool."""
    audit_log.append({
        "turn": turn,
        "tool": tool_name,
        "args": args,
        "decision": decision.decision,
        "decided_by": decision.hook,
        "reason": decision.reason,
        "hooks": [{"hook": r.hook, "decision": r.decision, "reason": r.reason} for r in all_hooks],
        "approved": approved,
        "outcome": outcome,
    })


def stop_completion_gate(workspace):
    """Stop hook: từ chối cho agent kết thúc nếu bộ unit test chưa đạt."""
    passed, output = workspace.run_tests()
    if passed:
        return HookResult("stop_completion_gate", "allow", "Toàn bộ unit test đã đạt, cho phép kết thúc."), output
    return HookResult("stop_completion_gate", "deny", "Từ chối kết thúc: unit test đang đỏ, hãy sửa code cho đến khi test đạt."), output
