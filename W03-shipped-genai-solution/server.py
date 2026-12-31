"""HTTP service (Python stdlib) triển khai BookRoom Release-Notes Assistant.

Endpoints:
- GET  /health             -> trạng thái service, owner, active_release, kill_switch, pinned model
- GET  /metrics            -> báo cáo monitoring, SLO và drift alert (ghi alerts.jsonl nếu có drift)
- POST /generate           -> sinh release notes end-to-end cho {"release_id": "v2.4.0"}
- POST /feedback           -> ghi nhận phản hồi người dùng {"trace_id": "...", "rating": 5, "comment": "..."}
- POST /admin/kill-switch  -> (CẦN X-Admin-Token / Bearer) bật/tắt kill switch & lưu bền vững state.json
- POST /admin/rollback     -> (CẦN X-Admin-Token / Bearer) chuyển phiên bản active_release & lưu bền vững
"""
from __future__ import annotations

import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from config import DEFAULT_STATE_PATH, RuntimeConfig
from gemini import call_model
from pipeline import (
    DEFAULT_ALERTS_PATH,
    DEFAULT_CACHE_PATH,
    DEFAULT_DLQ_PATH,
    DEFAULT_FEEDBACK_PATH,
    DEFAULT_TRACES_PATH,
    PersistentIdempotencyCache,
    compute_monitoring_report,
    read_known_trace_ids,
    record_feedback,
    run_release_notes_pipeline,
)
from tools import DEFAULT_RELEASES_PATH


STATUS_TO_HTTP = {
    "ok": 200,
    "ok_rollback": 200,
    "stopped_input_gate": 422,
    "failed_output_gate": 502,
    "model_error": 502,
    "killed": 503,
    "timeout": 504,
}


def make_handler(
    *,
    config: RuntimeConfig,
    releases_path: Path = DEFAULT_RELEASES_PATH,
    traces_path: Path = DEFAULT_TRACES_PATH,
    feedback_path: Path = DEFAULT_FEEDBACK_PATH,
    dlq_path: Path = DEFAULT_DLQ_PATH,
    alerts_path: Path = DEFAULT_ALERTS_PATH,
    cache_path: Path | None = DEFAULT_CACHE_PATH,
    caller: Callable[..., dict] = call_model,
):
    idempotency_cache = PersistentIdempotencyCache(path=cache_path)

    class Handler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length == 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("JSON body phải là object.")
            return data

        def _check_admin_auth(self) -> bool:
            if not config.admin_token:
                # Fail-closed nếu chưa cấu hình token quản trị.
                self._send_json(503, {"error": "Chưa cấu hình W03_ADMIN_TOKEN cho endpoint quản trị."})
                return False
            token = (self.headers.get("X-Admin-Token") or "").strip()
            if not token:
                auth_header = (self.headers.get("Authorization") or "").strip()
                if auth_header.lower().startswith("bearer "):
                    token = auth_header[7:].strip()
            if not token or not hmac.compare_digest(token, config.admin_token):
                self._send_json(401, {"error": "Thiếu hoặc sai X-Admin-Token / Bearer token."})
                return False
            return True

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send_json(200, {"status": "degraded" if config.kill_switch else "ok", **config.to_dict()})
                return
            if self.path == "/metrics":
                report = compute_monitoring_report(
                    traces_path=traces_path,
                    feedback_path=feedback_path,
                    alerts_path=alerts_path,
                )
                self._send_json(200, report)
                return
            self._send_json(404, {"error": f"Không tìm thấy route GET {self.path}"})

        def do_POST(self) -> None:  # noqa: N802
            try:
                body = self._read_json()
            except ValueError as exc:  # gồm JSON hỏng, sai UTF-8, Content-Length sai
                self._send_json(400, {"error": str(exc)})
                return

            if self.path == "/generate":
                release_id = str(body.get("release_id") or "").strip()
                if not release_id:
                    self._send_json(400, {"error": "Thiếu release_id."})
                    return
                # Sinh lại bỏ qua cache là tốn tiền thật nên chỉ admin được dùng.
                force_replay = body.get("force_replay") is True
                if force_replay and not self._check_admin_auth():
                    return
                res = run_release_notes_pipeline(
                    release_id,
                    config=config,
                    releases_path=releases_path,
                    traces_path=traces_path,
                    dlq_path=dlq_path,
                    idempotency_cache=idempotency_cache,
                    caller=caller,
                    force_replay=force_replay,
                )
                code = STATUS_TO_HTTP.get(res.status, 500)
                self._send_json(code, res.to_dict())
                return

            if self.path == "/feedback":
                trace_id = str(body.get("trace_id") or "").strip()
                if not trace_id or "rating" not in body:
                    self._send_json(400, {"error": "Thiếu trace_id hoặc rating."})
                    return
                if trace_id not in read_known_trace_ids(traces_path):
                    self._send_json(404, {"error": f"Không có lượt chạy nào mang trace_id {trace_id!r}."})
                    return
                try:
                    entry = record_feedback(
                        trace_id=trace_id,
                        rating=int(body["rating"]),
                        comment=str(body.get("comment") or ""),
                        issue_type=str(body.get("issue_type") or "none"),
                        feedback_path=feedback_path,
                    )
                except (TypeError, ValueError) as exc:
                    self._send_json(400, {"error": f"rating không hợp lệ: {exc}"})
                    return
                self._send_json(201, entry)
                return

            if self.path == "/admin/kill-switch":
                if not self._check_admin_auth():
                    return
                enabled = body.get("enabled")
                if not isinstance(enabled, bool):
                    self._send_json(400, {"error": "'enabled' phải là true hoặc false (boolean)."})
                    return
                reason = str(body.get("reason") or "")
                config.set_kill_switch(enabled, reason)
                self._send_json(200, {"kill_switch": config.kill_switch, "reason": config.kill_switch_reason})
                return

            if self.path == "/admin/rollback":
                if not self._check_admin_auth():
                    return
                target = str(body.get("target_release") or "v0.9.0-baseline")
                try:
                    active = config.rollback(target)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(200, {"active_release": active})
                return

            self._send_json(404, {"error": f"Không tìm thấy route POST {self.path}"})

    return Handler


def main() -> None:
    port = int(os.environ.get("PORT") or "8080")
    host = os.environ.get("HOST") or "127.0.0.1"
    cfg = RuntimeConfig.load_with_persistence(DEFAULT_STATE_PATH)
    server = ThreadingHTTPServer((host, port), make_handler(config=cfg))
    print(
        f"{cfg.to_dict()['service']} đang chạy tại http://{host}:{port} "
        f"(active_release={cfg.active_release}, kill_switch={cfg.kill_switch}, auth={bool(cfg.admin_token)})"
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
