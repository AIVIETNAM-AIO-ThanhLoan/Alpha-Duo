"""Sinh scripts/seed-data.json và scripts/seed-expectations.json.

Chạy từ thư mục gốc repo:  python -m scripts.seed [--today YYYY-MM-DD]
"""

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

from .forecast import expectations
from .generate import build_user
from .personas import PERSONAS

SCRIPTS_DIR = Path(__file__).resolve().parent.parent


def build_all(today: date) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    items: list[dict[str, Any]] = []
    users: dict[str, Any] = {}
    for persona in PERSONAS:
        seed = build_user(persona, today)
        items += seed.items
        users[seed.user_id] = expectations(seed.items, today, seed.opening_balance)
    return items, {"today": today.isoformat(), "formulaVersion": 1, "users": users}


def write_json(path: Path, data: object) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Sinh dữ liệu mẫu cho bảng ViBan.")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    parser.add_argument("--out-dir", type=Path, default=SCRIPTS_DIR)
    args = parser.parse_args()

    items, expected = build_all(args.today)
    write_json(args.out_dir / "seed-data.json", items)
    write_json(args.out_dir / "seed-expectations.json", expected)

    print(f"Ngày chạy: {args.today} — {len(items)} bản ghi")
    for user_id, e in expected["users"].items():
        print(
            f"- {user_id}: đầu kỳ {e['openingBalance']:,}đ, số dư {e['balance']:,}đ, "
            f"hết tiền {e['runOutDate'] or 'không'}, cuối kỳ {e['shortfallAtPayday']:,}đ"
        )


if __name__ == "__main__":
    main()
