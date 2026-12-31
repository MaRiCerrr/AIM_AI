"""Cấu hình vận hành cho W03 — BookRoom Release-Notes Assistant.

Tập trung toàn bộ thông tin governance & persistence vào một nơi:
- Ownership & escalation
- Model version pinning & prompt version
- Kill switch (qua biến môi trường, runtime API có auth token, lưu bền vững state.json)
- Rollback target (v0.9.0-baseline xác định, không gọi LLM)
- NFR / SLO targets (latency, cost per task, availability, data residency)
"""
from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SERVICE_NAME = "bookroom-release-notes-assistant"
SERVICE_VERSION = "1.0.0"

ROOT = Path(__file__).parent
# Mọi dữ liệu vận hành (state, cache, trace, feedback, DLQ, alert) nằm trong DATA_DIR.
# Trong container đặt W03_DATA_DIR=/data và gắn volume để tạo lại container không mất kill switch/rollback.
DATA_DIR = Path(os.environ.get("W03_DATA_DIR") or ROOT)
DEFAULT_STATE_PATH = DATA_DIR / "state.json"

# Model & prompt pinning (tuyệt đối không dùng tag trôi nổi như "latest")
PINNED_MODEL_VERSION = os.environ.get("W03_PINNED_MODEL") or "gemini-3.5-flash-lite"
FALLBACK_MODEL_VERSION = "deterministic-template-v0.9.0"
PROMPT_VERSION = "v1.1.0"

# Release versions cho rollback tức thì
RELEASE_V1 = "v1.0.0"
RELEASE_ROLLBACK = "v0.9.0-baseline"
VALID_RELEASES = (RELEASE_V1, RELEASE_ROLLBACK)

OWNER_INFO: dict[str, Any] = {
    "service": SERVICE_NAME,
    "owner_name": "Viet (AI Augmented Engineer)",
    "team": "BookRoom Platform / AI Engineering",
    "on_call": "oncall-bookroom-ai@example.local",
    "escalation": "Tech Lead BookRoom Platform (SLA phản hồi <= 30 phút cho P1)",
    "review_cadence": "Hàng tuần (mẫu review người thật + kiểm tra drift SLO)",
}

SLOS: dict[str, Any] = {
    "latency_p95_seconds": 15.0,
    "cost_per_task_usd_max": 0.002,
    "availability_target_pct": 99.5,
    "hallucination_drop_rate_max": 0.25,
    "min_user_rating": 3.5,
    "error_rate_max": 0.05,
    "data_residency": "Không lưu trữ phía provider (store=False); chỉ gửi metadata PR đã ẩn PII; dữ liệu vận hành lưu cục bộ.",
}

SECURITY_CONTROLS: dict[str, Any] = {
    "store_at_provider": False,
    "secrets_source": "GEMINI_API_KEY & W03_ADMIN_TOKEN từ biến môi trường / .env cục bộ (không commit, không ghi log)",
    "admin_auth": "X-Admin-Token hoặc Authorization: Bearer <W03_ADMIN_TOKEN> (so sánh hằng thời gian hmac.compare_digest)",
    "prompt_injection_defense": "Chuẩn hóa ký tự ẩn, ẩn email/SĐT/secret, lọc mẫu EN/VI/role-spoof ở tầng sanitize + cô lập dữ liệu trong thẻ <untrusted_pr_data>",
    "least_privilege_tools": ["fetch_release_changes", "sanitize_and_validate_input", "format_markdown_notes"],
    "grounded_output": "Kiểm tra citation change_id có thật + đối chiếu số liệu & từ khóa ngữ nghĩa với dữ liệu PR gốc",
}

_state_lock = threading.Lock()


def atomic_write_json(path: Path, payload: Any) -> None:
    """Ghi JSON nguyên tử qua file tạm + os.replace để tránh hỏng file khi crash/restart."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, path)


@dataclass
class RuntimeConfig:
    """Trạng thái cấu hình hỗ trợ lưu bền vững qua state.json khi restart."""

    active_release: str = field(
        default_factory=lambda: os.environ.get("W03_ACTIVE_RELEASE") or RELEASE_V1
    )
    kill_switch: bool = field(
        default_factory=lambda: (os.environ.get("W03_KILL_SWITCH") or "").strip().lower()
        in {"1", "true", "yes", "on"}
    )
    kill_switch_reason: str = ""
    pinned_model_version: str = PINNED_MODEL_VERSION
    prompt_version: str = PROMPT_VERSION
    timeout_seconds: float = 60.0
    max_changes_per_release: int = 50
    max_desc_chars: int = 1200
    admin_token: str = field(default_factory=lambda: os.environ.get("W03_ADMIN_TOKEN") or "")
    state_path: Path | None = None

    def __post_init__(self) -> None:
        if self.active_release not in VALID_RELEASES:
            raise ValueError(f"W03_ACTIVE_RELEASE không hợp lệ: {self.active_release!r}. Chỉ hỗ trợ {VALID_RELEASES}.")

    def set_kill_switch(self, enabled: bool, reason: str = "") -> None:
        with _state_lock:
            self.kill_switch = bool(enabled)
            self.kill_switch_reason = reason.strip() if enabled else ""
            self.save_state()

    def rollback(self, target_release: str = RELEASE_ROLLBACK) -> str:
        if target_release not in VALID_RELEASES:
            raise ValueError(f"Release không hợp lệ: {target_release}. Chỉ hỗ trợ {VALID_RELEASES}.")
        with _state_lock:
            self.active_release = target_release
            self.save_state()
            return self.active_release

    def save_state(self) -> None:
        if self.state_path is None:
            return
        atomic_write_json(
            self.state_path,
            {
                "active_release": self.active_release,
                "kill_switch": self.kill_switch,
                "kill_switch_reason": self.kill_switch_reason,
                "pinned_model_version": self.pinned_model_version,
                "prompt_version": self.prompt_version,
            },
        )

    @classmethod
    def load_with_persistence(cls, state_path: Path = DEFAULT_STATE_PATH) -> RuntimeConfig:
        """Tải trạng thái đã lưu từ state.json (ưu tiên env nếu có W03_KILL_SWITCH / W03_ACTIVE_RELEASE)."""
        cfg = cls(state_path=state_path)
        if state_path.exists():
            try:
                saved = json.loads(state_path.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    if not os.environ.get("W03_ACTIVE_RELEASE") and saved.get("active_release") in VALID_RELEASES:
                        cfg.active_release = str(saved["active_release"])
                    if not os.environ.get("W03_KILL_SWITCH") and "kill_switch" in saved:
                        cfg.kill_switch = bool(saved["kill_switch"])
                        cfg.kill_switch_reason = str(saved.get("kill_switch_reason") or "")
            except (OSError, ValueError):
                pass
        return cfg

    def to_dict(self) -> dict[str, Any]:
        return {
            "service": SERVICE_NAME,
            "service_version": SERVICE_VERSION,
            "active_release": self.active_release,
            "kill_switch": self.kill_switch,
            "kill_switch_reason": self.kill_switch_reason,
            "pinned_model_version": self.pinned_model_version,
            "prompt_version": self.prompt_version,
            "timeout_seconds": self.timeout_seconds,
            "admin_auth_configured": bool(self.admin_token),
            "persistent_state": self.state_path is not None,
            "owner": OWNER_INFO,
            "slos": SLOS,
            "security_controls": SECURITY_CONTROLS,
        }
