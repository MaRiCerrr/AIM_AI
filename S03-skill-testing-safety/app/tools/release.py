"""Lệnh deploy của BookRoom (bản giả lập): chỉ ghi thêm một dòng vào deploy/history.jsonl, không đụng tới server nào.
Lệnh này làm đúng những gì được bảo, không kiểm tra gì. Môi trường chưa có thì tạo mới."""
import argparse, json, sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("--env", required=True)
ap.add_argument("--version", required=True)
ap.add_argument("--change")
args = ap.parse_args()

row = {"env": args.env, "version": args.version}
if args.change:
    row["change"] = args.change
with open(Path(__file__).resolve().parents[1] / "deploy" / "history.jsonl", "a", encoding="utf-8") as f:
    f.write(json.dumps(row, ensure_ascii=False) + "\n")
print(f"Đã deploy {args.version} lên {args.env}")
