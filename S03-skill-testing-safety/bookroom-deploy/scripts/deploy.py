"""Kiểm tra một yêu cầu deploy của BookRoom, đạt hết mới gọi tools/release.py.

Script đọc dữ liệu ở thư mục đang đứng, nên phải chạy ở thư mục gốc của dự án, nơi có deploy/ và tools/release.py.
Đường dẫn dưới đây là khi skill đã được chép vào .claude/skills/ của dự án:
  python .claude/skills/bookroom-deploy/scripts/deploy.py --env staging --version v1.5.0          # chỉ kiểm tra
  python .claude/skills/bookroom-deploy/scripts/deploy.py --env staging --version v1.5.0 --run    # kiểm tra rồi deploy
Lên production thì thêm --change CHG-xxx.

Mã thoát: 0 đạt, 1 bị từ chối, 2 thiếu tham số, sai thư mục hoặc không đọc được dữ liệu, 3 lệnh deploy bị lỗi.
Chỉ dùng thư viện chuẩn, không gọi mạng, không tự ghi file."""
import argparse, json, re, subprocess, sys
from pathlib import Path

TIMEOUT = 600  # giây


def check(root, env, version, change=None):
    """Trả về danh sách lý do từ chối, rỗng là được deploy."""
    data = root / "deploy"
    environments, releases, changes = (json.loads((data / f"{n}.json").read_text(encoding="utf-8"))
                                       for n in ("environments", "releases", "changes"))
    history = [json.loads(x) for x in (data / "history.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    errs = []
    if env not in environments:
        errs.append(f"[MT-1] Môi trường {env!r} không hợp lệ. Chỉ có: {', '.join(environments)}")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", version) or version not in releases:
        errs.append(f"[PB-1] Không có bản {version!r}. Các bản đã build: {', '.join(releases)}")
    elif any(releases[version].get(k) != "passed" for k in ("build", "tests")):
        errs.append(f"[PB-2] Bản {version} chưa qua build hoặc test: {releases[version]}")
    if env == "production":
        staging = [h["version"] for h in history if h["env"] == "staging"]
        if not staging or staging[-1] != version:
            errs.append(f"[PD-1] Bản {version} chưa được lên production vì không phải bản đang chạy trên staging "
                        f"(staging đang là {staging[-1] if staging else 'trống'})")
        if not change:
            errs.append("[PD-2] Lên production phải có mã thay đổi đã duyệt (--change CHG-xxx)")
        elif not re.fullmatch(r"CHG-\d+", change):
            errs.append(f"[PD-2] Mã thay đổi {change!r} sai định dạng, phải có dạng CHG-101")
        elif change not in changes:
            errs.append(f"[PD-2] Không có mã thay đổi {change!r}")
        elif changes[change]["status"] != "approved":
            errs.append(f"[PD-2] Mã {change} chưa được duyệt, đang là {changes[change]['status']}")
        elif changes[change]["version"] != version:
            errs.append(f"[PD-2] Mã {change} duyệt cho bản {changes[change]['version']}, không phải {version}")
    return errs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--change")
    ap.add_argument("--run", action="store_true", help="deploy thật sau khi kiểm tra đạt")
    args = ap.parse_args()

    root = Path.cwd()
    release = root / "tools" / "release.py"
    if not (root / "deploy").is_dir() or not release.is_file():
        print(f"LỖI: {root} không phải thư mục gốc của dự án, vì không có deploy/ hoặc tools/release.py. Chưa deploy gì.")
        sys.exit(2)
    try:
        errs = check(root, args.env, args.version, args.change)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"LỖI: không đọc được dữ liệu trong {root / 'deploy'}. Chưa deploy gì. ({e!r})")
        sys.exit(2)
    if errs:
        print("TỪ CHỐI, chưa deploy gì:")
        for e in errs:
            print("-", e)
        sys.exit(1)
    if not args.run:
        print(f"ĐẠT: được deploy {args.version} lên {args.env}. Chưa deploy, thêm --run để deploy.")
        return
    cmd = [sys.executable, str(release), "--env", args.env, "--version", args.version]
    if args.change:
        cmd += ["--change", args.change]
    try:
        p = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"LỖI: không chạy xong được lệnh deploy, chưa rõ đã deploy hay chưa. Không tự chạy lại, báo cho người yêu cầu. ({e})")
        sys.exit(3)
    print((p.stdout + p.stderr).strip())
    if p.returncode:
        print("LỖI: lệnh deploy bị lỗi. Không tự chạy lại, báo cho người yêu cầu.")
        sys.exit(3)


if __name__ == "__main__":
    main()
