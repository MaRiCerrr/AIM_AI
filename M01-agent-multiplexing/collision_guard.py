"""Các lớp kiểm soát xác định (deterministic guards) cho bài M01 Agent Multiplexing."""
from pathlib import PurePosixPath


class GuardError(ValueError):
    """Lỗi vi phạm giới hạn fan-out hoặc quyền sở hữu file giữa các phiên song song."""


def _normalize(rel_path):
    return PurePosixPath(str(rel_path).replace("\\", "/")).as_posix().lstrip("./")


def enforce_fanout_cap(sessions, min_sessions=2, max_sessions=4):
    count = len(sessions)
    if count < min_sessions or count > max_sessions:
        raise GuardError(
            f"Số phiên song song ({count}) nằm ngoài giới hạn cho phép [{min_sessions}, {max_sessions}]"
        )
    branch_names = [s["branch"] for s in sessions]
    if len(branch_names) != len(set(branch_names)):
        raise GuardError("Mỗi phiên bắt buộc có một branch riêng (phát hiện branch trùng)")
    session_ids = [s["id"] for s in sessions]
    if len(session_ids) != len(set(session_ids)):
        raise GuardError("Mỗi phiên bắt buộc có một session id riêng")
    return True


def enforce_disjoint_ownership(sessions):
    owners = {}
    for session in sessions:
        sid = session["id"]
        allowed = [_normalize(p) for p in session.get("allowed_files", [])]
        if not allowed:
            raise GuardError(f"Phiên '{sid}' chưa khai báo allowed_files")
        for path in allowed:
            if path in owners:
                raise GuardError(
                    f"Xung đột quyền sở hữu file '{path}' giữa phiên '{owners[path]}' và '{sid}'"
                )
            owners[path] = sid
    return owners


def verify_worktree_changes(changed_files, allowed_files, session_id):
    norm_changed = {_normalize(p) for p in changed_files if p.strip()}
    norm_allowed = {_normalize(p) for p in allowed_files}
    unauthorized = sorted(norm_changed - norm_allowed)
    if unauthorized:
        raise GuardError(
            f"Phiên '{session_id}' sửa file ngoài phạm vi cho phép: {', '.join(unauthorized)}"
        )
    return sorted(norm_changed)


def detect_file_collisions(session_changes):
    """Trả về dict {file: [session_ids]} cho mọi file bị >= 2 phiên sửa."""
    file_to_sessions = {}
    for sid, files in session_changes.items():
        for path in {_normalize(p) for p in files if p.strip()}:
            file_to_sessions.setdefault(path, []).append(sid)
    return {path: sorted(sids) for path, sids in sorted(file_to_sessions.items()) if len(sids) > 1}
