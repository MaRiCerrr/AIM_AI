"""Bộ điều phối M01: chạy 2-4 phiên agent song song trên các git worktree/branch cô lập."""
import json
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from collision_guard import (
    GuardError,
    detect_file_collisions,
    enforce_disjoint_ownership,
    enforce_fanout_cap,
    verify_worktree_changes,
)
from graders import grade_docs, grade_review, grade_tests, strip_code_fence
from session_specs import MAX_SESSIONS, MIN_SESSIONS, SESSIONS


def _git(args, cwd):
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} thất bại: {proc.stderr.strip() or proc.stdout.strip()}")
    return proc.stdout.strip()


def _init_sandbox_repo(root, source_code):
    repo = Path(root) / "sandbox"
    (repo / "api_service").mkdir(parents=True, exist_ok=True)
    (repo / "api_service" / "booking_api.py").write_text(source_code, encoding="utf-8")
    (repo / "outputs").mkdir(parents=True, exist_ok=True)
    (repo / "outputs" / ".gitkeep").write_text("", encoding="utf-8")

    _git(["init", "-b", "main"], repo)
    _git(["config", "user.name", "AIM M01 Runner"], repo)
    _git(["config", "user.email", "m01@local.invalid"], repo)
    _git(["add", "."], repo)
    _git(["commit", "-m", "Khởi tạo api_service/booking_api.py làm mốc chung"], repo)
    base_sha = _git(["rev-parse", "HEAD"], repo)
    return repo, base_sha


def _run_one_session(session, worktree_path, base_sha, source_code, model_fn):
    t0 = time.monotonic()
    prompt = session["task_prompt"].format(source_code=source_code)
    steps = [{"type": "user_input", "content": [{"type": "text", "text": prompt}]}]
    result = model_fn(
        system=session["system"],
        steps=steps,
        tools=None,
        output_tokens=session.get("max_output_tokens", 2048),
        timeout=session.get("timeout_s", 90),
    )
    text = result["text"]
    if session["owned_file"].endswith((".py", ".md")):
        text = strip_code_fence(text) + "\n"
    else:
        text = text.strip() + "\n"

    target = Path(worktree_path) / session["owned_file"]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")

    _git(["add", "-A"], worktree_path)
    status = _git(["status", "--porcelain"], worktree_path)
    changed_from_status = []
    for line in status.splitlines():
        if len(line) > 3:
            changed_from_status.append(line[3:].strip())

    _git(["commit", "-m", f"M01 ({session['id']}): {session['title']}"], worktree_path)
    changed_files = [
        line.strip()
        for line in _git(["diff", "--name-only", f"{base_sha}..HEAD"], worktree_path).splitlines()
        if line.strip()
    ]
    verified_files = verify_worktree_changes(changed_files, session["allowed_files"], session["id"])
    commit_sha = _git(["rev-parse", "HEAD"], worktree_path)

    return {
        "id": session["id"],
        "title": session["title"],
        "branch": session["branch"],
        "commit_sha": commit_sha[:12],
        "owned_file": session["owned_file"],
        "changed_files": verified_files or changed_from_status,
        "content": text,
        "usage": result["usage"],
        "model_latency_s": result.get("latency_s", 0.0),
        "wall_s": round(time.monotonic() - t0, 2),
        "isolated_context": True,
        "messages_in_context": len(steps),
    }


def _evaluate_workspace(workspace_dir):
    root = Path(workspace_dir)
    test_path = root / "outputs" / "test_booking_api.py"
    docs_path = root / "outputs" / "API_DOCS.md"
    review_path = root / "outputs" / "API_REVIEW.md"

    tests_grade = grade_tests(test_path, cwd=root)
    docs_text = docs_path.read_text(encoding="utf-8") if docs_path.exists() else ""
    review_text = review_path.read_text(encoding="utf-8") if review_path.exists() else ""

    return {
        "tests": tests_grade,
        "docs": grade_docs(docs_text),
        "api_review": grade_review(review_text),
    }


def run_parallel_multiplexing(source_code, model_fn, sessions=None):
    active_sessions = list(sessions if sessions is not None else SESSIONS)
    enforce_fanout_cap(active_sessions, min_sessions=MIN_SESSIONS, max_sessions=MAX_SESSIONS)
    ownership_map = enforce_disjoint_ownership(active_sessions)

    wall_start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="m01_worktrees_") as tmp:
        tmp_path = Path(tmp)
        repo, base_sha = _init_sandbox_repo(tmp_path, source_code)
        worktrees = {}
        for s in active_sessions:
            wt = tmp_path / f"wt-{s['id']}"
            _git(["worktree", "add", "-b", s["branch"], str(wt), base_sha], repo)
            worktrees[s["id"]] = wt

        session_results = {}
        errors = {}
        with ThreadPoolExecutor(max_workers=len(active_sessions)) as pool:
            futures = {
                pool.submit(_run_one_session, s, worktrees[s["id"]], base_sha, source_code, model_fn): s["id"]
                for s in active_sessions
            }
            for fut in as_completed(futures):
                sid = futures[fut]
                try:
                    session_results[sid] = fut.result()
                except Exception as exc:
                    errors[sid] = str(exc)

        if errors:
            raise RuntimeError(f"Có phiên thất bại: {json.dumps(errors, ensure_ascii=False)}")

        ordered_results = [session_results[s["id"]] for s in active_sessions]
        changes_by_session = {r["id"]: r["changed_files"] for r in ordered_results}
        collisions = detect_file_collisions(changes_by_session)
        if collisions:
            raise GuardError(f"Phát hiện xung đột file giữa các phiên: {collisions}")

        # Integration owner (coordinator) merges each branch sequentially on `main`
        merge_log = []
        for r in ordered_results:
            _git(["merge", "--no-ff", r["branch"], "-m", f"Gộp {r['branch']} vào main"], repo)
            merge_sha = _git(["rev-parse", "HEAD"], repo)
            merge_log.append({
                "branch": r["branch"],
                "session_id": r["id"],
                "merge_commit": merge_sha[:12],
                "files": r["changed_files"],
                "conflict": False,
            })

        grades = _evaluate_workspace(repo)
        total_wall_s = round(time.monotonic() - wall_start, 2)

        outputs = {}
        for r in ordered_results:
            outputs[r["owned_file"]] = r["content"]

        # Clean up temporary worktrees before temp dir exits
        for wt in worktrees.values():
            _git(["worktree", "remove", "--force", str(wt)], repo)

        total_in = sum(r["usage"]["input_tokens"] for r in ordered_results)
        total_out = sum(r["usage"]["output_tokens"] for r in ordered_results)
        total_tok = sum(r["usage"]["total_tokens"] for r in ordered_results)

        return {
            "mode": "parallel_multiplexing",
            "session_count": len(ordered_results),
            "base_commit": base_sha[:12],
            "ownership_map": ownership_map,
            "collisions": collisions,
            "wall_s": total_wall_s,
            "sum_model_latency_s": round(sum(r["model_latency_s"] for r in ordered_results), 2),
            "usage": {
                "input_tokens": total_in,
                "output_tokens": total_out,
                "total_tokens": total_tok,
            },
            "sessions": [
                {k: v for k, v in r.items() if k != "content"}
                for r in ordered_results
            ],
            "merges": merge_log,
            "grades": grades,
            "outputs": outputs,
        }


def run_single_agent_baseline(source_code, model_fn, sessions=None):
    """Chạy tuần tự cả 3 tác vụ trong MỘT cửa sổ ngữ cảnh chung để làm baseline đối chứng."""
    active_sessions = list(sessions if sessions is not None else SESSIONS)
    wall_start = time.monotonic()
    shared_steps = []
    usage_total = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    per_task = []
    outputs = {}

    combined_system = (
        "Bạn là một kỹ sư AI đơn lẻ làm lần lượt 3 việc: viết unit test, viết tài liệu API và review API "
        "cho module api_service/booking_api.py. Hãy bám sát yêu cầu từng lượt và chỉ trả về đúng nội dung file."
    )

    for s in active_sessions:
        if not shared_steps:
            prompt = s["task_prompt"].format(source_code=source_code)
        else:
            # Reuse the same growing conversation context (no source re-send, but prior outputs accumulate)
            prompt = re.sub(r"```python.*?```", "(dùng lại mã nguồn booking_api.py ở lượt 1)", s["task_prompt"], flags=re.DOTALL)
        shared_steps.append({"type": "user_input", "content": [{"type": "text", "text": prompt}]})
        res = model_fn(
            system=combined_system,
            steps=list(shared_steps),
            tools=None,
            output_tokens=s.get("max_output_tokens", 2048),
            timeout=s.get("timeout_s", 90),
        )
        text = res["text"]
        if s["owned_file"].endswith((".py", ".md")):
            text = strip_code_fence(text) + "\n"
        else:
            text = text.strip() + "\n"
        outputs[s["owned_file"]] = text
        shared_steps.append({"type": "model_output", "content": [{"type": "text", "text": text}]})

        for k in usage_total:
            usage_total[k] += res["usage"][k]
        per_task.append({
            "id": s["id"],
            "owned_file": s["owned_file"],
            "usage": res["usage"],
            "model_latency_s": res.get("latency_s", 0.0),
            "messages_in_context": len(shared_steps) - 1,
        })

    with tempfile.TemporaryDirectory(prefix="m01_baseline_") as tmp:
        root = Path(tmp)
        (root / "api_service").mkdir(parents=True, exist_ok=True)
        (root / "api_service" / "booking_api.py").write_text(source_code, encoding="utf-8")
        for rel, content in outputs.items():
            out_path = root / rel
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(content, encoding="utf-8")
        grades = _evaluate_workspace(root)

    return {
        "mode": "single_agent_baseline",
        "session_count": 1,
        "wall_s": round(time.monotonic() - wall_start, 2),
        "usage": usage_total,
        "tasks": per_task,
        "grades": grades,
        "outputs": outputs,
    }
