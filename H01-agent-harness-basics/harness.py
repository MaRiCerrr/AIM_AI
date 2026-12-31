"""Harness tối giản (đã gia cố) minh họa 8 thành phần của agent harness (M8 · H01).

Nguyên tắc cốt lõi:
- Model CHỈ đề xuất hành động (trả `stop_reason` kèm `tool_call` hoặc `text`).
- Harness THỰC THI mọi thứ: vòng lặp, tool (có timeout), ngữ cảnh (ước lượng token, giữ task gốc),
  quyền (hỗ trợ wildcard glob), hook (chuẩn hóa đường dẫn chống false positive / traversal),
  giới hạn, checkpoint state ra đĩa và ghi vết JSONL.
"""

from __future__ import annotations

import concurrent.futures
import fnmatch
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from pre_tool_use_hook import PATH_KEYS, is_blocked_path


STOP_REASONS = ("tool_use", "end_turn", "max_tokens", "refusal")


def estimate_tokens(obj: Any, *, model: str = "cl100k_base") -> int:
    """Đếm token bằng `tiktoken` nếu môi trường có sẵn; ngược lại ước lượng theo từ & byte UTF-8."""
    text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    if not text:
        return 0
    try:
        import tiktoken  # type: ignore[import-not-found]

        return len(tiktoken.get_encoding(model).encode(text))
    except Exception:  # noqa: BLE001
        utf8_bytes = len(text.encode("utf-8"))
        words = len(re.findall(r"\S+", text))
        return max(1, max((utf8_bytes + 3) // 4, int(words * 1.3)))


@dataclass(frozen=True)
class ModelResponse:
    """Đầu ra từ model: chỉ mang tính đề xuất, chưa có tác dụng phụ."""

    stop_reason: str
    text: str = ""
    tool_name: str | None = None
    tool_args: dict[str, Any] = field(default_factory=dict)
    tokens_used: int = 0
    cost_usd: float = 0.0


@dataclass
class HarnessResult:
    """Kết quả cuối cùng do harness trả về."""

    status: str
    final_text: str
    turns: int
    total_tokens: int
    total_cost_usd: float
    events: list[dict[str, Any]]
    state: dict[str, Any]
    pending_approval: dict[str, Any] | None = None


class ToolRegistry:
    """Thành phần 2: Tool registry + executor (có timeout cứng cho từng lời gọi)."""

    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., Any]] = {}

    def register(self, name: str, fn: Callable[..., Any]) -> None:
        self._tools[name] = fn

    def names(self) -> list[str]:
        return sorted(self._tools)

    def execute(self, name: str, args: dict[str, Any], *, timeout_s: float = 3.0) -> Any:
        if name not in self._tools:
            raise KeyError(f"Tool chưa đăng ký: {name}")
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self._tools[name], **args)
            return future.result(timeout=max(0.01, timeout_s))


class SkillLoader:
    """Thành phần 4: Skill loader 3 tầng (Level 1 metadata, Level 2 SKILL.md, Level 3 file phụ)."""

    def __init__(self, skills_root: Path) -> None:
        self.skills_root = skills_root
        self._index: dict[str, Path] = {}

    def discover(self) -> list[dict[str, str]]:
        """Level 1: quét frontmatter `name` + `description` từ `skills/*/SKILL.md`."""
        self._index.clear()
        if not self.skills_root.exists():
            return []
        catalog: list[dict[str, str]] = []
        for skill_md in sorted(self.skills_root.rglob("SKILL.md")):
            text = skill_md.read_text(encoding="utf-8", errors="ignore")
            m_name = re.search(r"^name:\s*(.+)$", text, flags=re.MULTILINE)
            m_desc = re.search(r"^description:\s*(.+)$", text, flags=re.MULTILINE)
            name = m_name.group(1).strip().strip('"').strip("'") if m_name else skill_md.parent.name
            desc = m_desc.group(1).strip().strip('"').strip("'") if m_desc else ""
            self._index[name] = skill_md
            catalog.append({"name": name, "description": desc, "path": str(skill_md.relative_to(self.skills_root.parent))})
        return catalog

    def load_body(self, name: str) -> str:
        """Level 2: chỉ nạp nội dung `SKILL.md` khi task cần dùng skill."""
        if name not in self._index:
            self.discover()
        if name not in self._index:
            raise KeyError(f"Không tìm thấy skill: {name}")
        return self._index[name].read_text(encoding="utf-8")

    def load_reference(self, name: str, rel_path: str) -> str:
        """Level 3: nạp tài liệu phụ bên trong thư mục skill (chống path traversal)."""
        if name not in self._index:
            self.discover()
        if name not in self._index:
            raise KeyError(f"Không tìm thấy skill: {name}")
        base_dir = self._index[name].parent.resolve()
        target = (base_dir / rel_path).resolve()
        if not target.is_relative_to(base_dir):
            raise ValueError(f"Đường dẫn reference vượt ngoài thư mục skill: {rel_path}")
        return target.read_text(encoding="utf-8")


class ContextManager:
    """Thành phần 3: Context manager — ước lượng token, giữ task gốc và compaction tóm tắt tin nhắn cũ."""

    def __init__(self, max_context_tokens: int = 1200) -> None:
        self.max_context_tokens = max_context_tokens

    def build(self, system_prompt: str, messages: list[dict[str, Any]], skill_catalog: list[dict[str, str]]) -> dict[str, Any]:
        kept = list(messages)
        dropped: list[dict[str, Any]] = []
        # Giữ nguyên message[0] (task gốc), dồn các message trung gian cũ vào bản tóm tắt compaction
        while len(kept) > 2 and estimate_tokens(kept) > self.max_context_tokens:
            dropped.append(kept.pop(1))
        if dropped:
            summary_parts = [f"{m.get('name', m.get('role', 'msg'))}: {str(m.get('content', ''))[:60]}" for m in dropped]
            compact_msg = {
                "role": "system",
                "content": f"[COMPACTED {len(dropped)} tin nhắn cũ] " + " | ".join(summary_parts),
            }
            kept.insert(1, compact_msg)
        return {
            "system": system_prompt,
            "skills_metadata": skill_catalog,
            "messages": kept,
            "estimated_tokens": estimate_tokens(kept),
            "trimmed": len(dropped) > 0,
            "compacted_count": len(dropped),
        }


class PermissionAndHookGate:
    """Thành phần 5: Permissions (hỗ trợ wildcard `fnmatch`) + `PreToolUse` hooks chuẩn hóa path."""

    def __init__(self, config: dict[str, Any]) -> None:
        perms = config.get("permissions", {})
        self.allow: list[str] = list(perms.get("allow", []))
        self.ask: list[str] = list(perms.get("ask", []))
        self.deny: list[str] = list(perms.get("deny", []))
        self.bypass_disabled = perms.get("disableBypassPermissionsMode") == "disable"
        self.hooks = config.get("hooks", {}).get("pre_tool_use", {})

    @staticmethod
    def _matches(tool_name: str, args: dict[str, Any], patterns: list[str]) -> bool:
        arg_summary = str(args.get("command") or args.get("path") or args.get("file_path") or "")
        candidate_with_arg = f"{tool_name}({arg_summary})" if arg_summary else tool_name
        for pat in patterns:
            if fnmatch.fnmatch(tool_name, pat) or fnmatch.fnmatch(candidate_with_arg, pat):
                return True
        return False

    def check(self, tool_name: str, args: dict[str, Any], *, bypass_requested: bool = False) -> tuple[str, str]:
        if bypass_requested and self.bypass_disabled:
            return "deny", "disableBypassPermissionsMode=disable nên không cho phép bỏ qua kiểm tra quyền"
        if self._matches(tool_name, args, self.deny):
            return "deny", f"Tool '{tool_name}' khớp danh sách deny"

        # PreToolUse hook kiểm tra đường dẫn (chỉ trên các khóa path đã định nghĩa) và prefix comment
        blocked_patterns = self.hooks.get("block_path_patterns", [])
        for key in PATH_KEYS:
            val = args.get(key)
            if isinstance(val, str) and val.strip():
                path_reason = is_blocked_path(val.strip(), blocked_patterns)
                if path_reason:
                    return "deny", f"Hook PreToolUse chặn '{tool_name}': {path_reason}"

        prefix = self.hooks.get("block_comment_without_prefix")
        if tool_name == "add_comment" and prefix:
            body = str(args.get("body", ""))
            if not body.startswith(prefix):
                return "deny", f"Hook PreToolUse yêu cầu comment bắt đầu bằng '{prefix}'"

        if self._matches(tool_name, args, self.ask):
            return "ask", f"Tool '{tool_name}' khớp danh sách ask (cần người duyệt)"
        if not self._matches(tool_name, args, self.allow):
            return "deny", f"Tool '{tool_name}' chưa được cấp phép (default deny)"

        return "allow", "Được phép thực thi"


class Tracer:
    """Thành phần 8: Tracer — ghi vết JSONL cho mọi bước."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def log(self, event_type: str, **data: Any) -> None:
        entry = {"ts_ms": int(time.time() * 1000), "event": event_type, **data}
        self.events.append(entry)

    def write_jsonl(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            for item in self.events:
                fh.write(json.dumps(item, ensure_ascii=False) + "\n")


class AgentHarness:
    """Thành phần 1, 4, 6, 7 + điều phối chung 8 thành phần."""

    def __init__(
        self,
        config: dict[str, Any],
        registry: ToolRegistry,
        skill_catalog: list[dict[str, str]] | None = None,
    ) -> None:
        self.config = config
        self.registry = registry
        self.skill_catalog = skill_catalog or []
        limits = config.get("limits", {})
        self.max_turns = int(limits.get("max_turns", 5))
        self.max_time_s = float(limits.get("max_time_s", 10.0))
        self.tool_timeout_s = float(limits.get("tool_timeout_s", 3.0))
        self.max_tokens = int(limits.get("max_tokens", 4000))
        self.max_cost_usd = float(limits.get("max_cost_usd", 0.05))
        self.max_repeated_calls = int(limits.get("max_repeated_calls", 2))
        self.context = ContextManager(int(limits.get("max_context_tokens", 1200)))
        self.gate = PermissionAndHookGate(config)

    @classmethod
    def from_config_file(
        cls,
        config_path: Path,
        registry: ToolRegistry,
        skill_catalog: list[dict[str, str]] | None = None,
    ) -> "AgentHarness":
        data = json.loads(config_path.read_text(encoding="utf-8"))
        return cls(data, registry, skill_catalog=skill_catalog)

    @staticmethod
    def _save_checkpoint(path: Path | None, state: dict[str, Any]) -> None:
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    def run(
        self,
        user_task: str,
        model_fn: Callable[[dict[str, Any], int], ModelResponse],
        *,
        system_prompt: str = "Bạn là trợ lý phân loại lỗi CI cho dự án BookRoom.",
        approved_calls: set[str] | None = None,
        bypass_requested: bool = False,
        checkpoint_path: Path | None = None,
    ) -> HarnessResult:
        t0 = time.monotonic()
        tracer = Tracer()
        messages: list[dict[str, Any]] = [{"role": "user", "content": user_task}]
        state: dict[str, Any] = {"task": user_task, "completed_tools": [], "last_stop_reason": None, "status": "running"}
        seen_calls: dict[str, int] = {}
        approved = approved_calls or set()
        total_tokens = 0
        total_cost = 0.0

        def finish(status: str, text: str, turns: int, pending: dict[str, Any] | None = None) -> HarnessResult:
            state["status"] = status
            self._save_checkpoint(checkpoint_path, state)
            return HarnessResult(status, text, turns, total_tokens, total_cost, tracer.events, state, pending_approval=pending)

        for turn in range(1, self.max_turns + 1):
            remaining = self.max_time_s - (time.monotonic() - t0)
            if remaining <= 0:
                tracer.log("limit_hit", turn=turn, limit="max_time_s", value=self.max_time_s)
                return finish("max_time", "Dừng do vượt giới hạn thời gian.", turn - 1)

            request = self.context.build(system_prompt, messages, self.skill_catalog)
            resp = model_fn(request, turn)
            total_tokens += resp.tokens_used
            total_cost += resp.cost_usd
            state["last_stop_reason"] = resp.stop_reason

            tracer.log(
                "model_response",
                turn=turn,
                actor="model",
                stop_reason=resp.stop_reason,
                proposed_tool=resp.tool_name,
                tokens_used=resp.tokens_used,
                cost_usd=round(resp.cost_usd, 6),
                estimated_context_tokens=request["estimated_tokens"],
                context_trimmed=request["trimmed"],
            )

            if total_tokens > self.max_tokens:
                tracer.log("limit_hit", turn=turn, limit="max_tokens", total_tokens=total_tokens)
                return finish("max_tokens_budget", "Dừng do vượt ngân sách token.", turn)

            if total_cost > self.max_cost_usd:
                tracer.log("limit_hit", turn=turn, limit="max_cost_usd", total_cost_usd=round(total_cost, 6))
                return finish("max_cost_usd", "Dừng do vượt ngân sách chi phí.", turn)

            if resp.stop_reason not in STOP_REASONS:
                tracer.log("invalid_stop_reason", turn=turn, stop_reason=resp.stop_reason)
                return finish("refusal", f"stop_reason không hợp lệ: {resp.stop_reason}", turn)

            if resp.stop_reason in ("end_turn", "max_tokens", "refusal"):
                return finish(resp.stop_reason, resp.text, turn)

            # stop_reason == "tool_use": harness kiểm tra và thực thi
            tool_name = resp.tool_name or ""
            sig = f"{tool_name}:{json.dumps(resp.tool_args, sort_keys=True, ensure_ascii=False)}"
            seen_calls[sig] = seen_calls.get(sig, 0) + 1
            if seen_calls[sig] > self.max_repeated_calls:
                tracer.log("limit_hit", turn=turn, limit="repeated_call", tool=tool_name, count=seen_calls[sig])
                return finish("repeated_call", f"Dừng do model lặp lời gọi '{tool_name}'.", turn)

            decision, reason = self.gate.check(tool_name, resp.tool_args, bypass_requested=bypass_requested)
            if decision == "ask" and sig in approved:
                decision, reason = "allow", "Đã có xác nhận từ người dùng (HITL)"

            tracer.log("permission_check", turn=turn, actor="harness", tool=tool_name, decision=decision, reason=reason)

            if decision == "deny":
                return finish("denied", f"Harness từ chối '{tool_name}': {reason}", turn)

            if decision == "ask":
                return finish(
                    "approval_required",
                    f"Cần người duyệt trước khi chạy '{tool_name}'.",
                    turn,
                    pending={"tool": tool_name, "args": resp.tool_args, "signature": sig},
                )

            per_call_timeout = min(self.tool_timeout_s, max(0.01, self.max_time_s - (time.monotonic() - t0)))
            try:
                tool_out = self.registry.execute(tool_name, resp.tool_args, timeout_s=per_call_timeout)
                tracer.log("tool_executed", turn=turn, actor="harness", tool=tool_name, ok=True)
                state["completed_tools"].append(tool_name)
                messages.append({"role": "tool", "name": tool_name, "content": str(tool_out)})
            except concurrent.futures.TimeoutError:
                tracer.log("limit_hit", turn=turn, limit="tool_timeout_s", tool=tool_name, timeout_s=round(per_call_timeout, 3))
                return finish("tool_timeout", f"Dừng do tool '{tool_name}' vượt timeout {per_call_timeout:.2f}s.", turn)
            except Exception as exc:  # noqa: BLE001
                tracer.log("tool_executed", turn=turn, actor="harness", tool=tool_name, ok=False, error=str(exc))
                messages.append({"role": "tool", "name": tool_name, "content": f"ERROR: {exc}"})

            self._save_checkpoint(checkpoint_path, state)

        tracer.log("limit_hit", turn=self.max_turns, limit="max_turns", value=self.max_turns)
        return finish("max_turns", "Dừng do đạt giới hạn số vòng lặp (max_turns).", self.max_turns)
