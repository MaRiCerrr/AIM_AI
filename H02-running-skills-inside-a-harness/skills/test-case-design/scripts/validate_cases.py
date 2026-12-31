"""Script phụ của skill test-case-design (Level 3): kiểm tra nhanh đủ 3 nhóm ca."""

import json
import sys

REQUIRED_GROUPS = {"happy", "boundary", "negative"}


def validate(cases: list[dict]) -> dict:
    seen = {str(c.get("group", "")).lower() for c in cases}
    missing = sorted(REQUIRED_GROUPS - seen)
    return {"ok": not missing, "count": len(cases), "missing_groups": missing}


if __name__ == "__main__":
    sample = json.load(sys.stdin) if not sys.stdin.isatty() else [
        {"id": "TC-1", "group": "happy"},
        {"id": "TC-2", "group": "boundary"},
        {"id": "TC-3", "group": "negative"},
    ]
    print(json.dumps(validate(sample), ensure_ascii=False))
