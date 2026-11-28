"""Load scripts/seed-data.json into the ViBan table. Run by hand, never from CI or Lambda:

    cd backend && python -m tools.load_seed --region <region> [--table ViBan]

Uses the caller's own AWS credentials (BatchWriteItem). Re-running overwrites the same keys.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import boto3

from app.adapters.dynamodb.items import (
    profile_from_item,
    recurring_from_item,
    reminder_from_item,
    transaction_from_item,
)

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

SEED_FILE = Path(__file__).resolve().parents[2] / "scripts" / "seed-data.json"
KNOWN_TYPES = {"PROFILE", "RECUR", "REMIND", "TX", "CONV", "MSG"}
_VALIDATORS: dict[str, Callable[[Mapping[str, object]], object]] = {
    "RECUR": recurring_from_item,
    "REMIND": reminder_from_item,
    "TX": transaction_from_item,
}


class SeedError(Exception):
    """The seed file does not match docs/data-model.md; nothing was written."""


def _check(item: Mapping[str, object]) -> str:
    pk, sk, entity = item.get("PK"), item.get("SK"), item.get("entityType")
    if not (isinstance(pk, str) and pk.startswith("USER#") and isinstance(sk, str) and sk):
        raise SeedError(f"item without a valid PK/SK: {sk!r}")
    if entity not in KNOWN_TYPES:
        raise SeedError(f"{sk}: unknown entityType {entity!r}")
    if entity == "PROFILE":
        profile_from_item(pk.removeprefix("USER#"), item)
    elif entity in _VALIDATORS:
        _VALIDATORS[entity](item)
    return str(entity)


def read_seed(path: Path = SEED_FILE) -> tuple[list[dict[str, object]], Counter[str]]:
    """Parse and validate every item first, so a bad file never half-loads."""
    items: list[dict[str, object]] = json.loads(path.read_text(encoding="utf-8"))
    counts = Counter(_check(item) for item in items)
    return items, counts


def load(table: Table, items: Sequence[Mapping[str, object]]) -> int:
    with table.batch_writer(overwrite_by_pkeys=["PK", "SK"]) as batch:
        for item in items:
            batch.put_item(Item=dict(item))
    return len(items)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", required=True)
    parser.add_argument("--table", default="ViBan")
    parser.add_argument("--file", type=Path, default=SEED_FILE)
    args = parser.parse_args(argv)

    items, counts = read_seed(args.file)
    table = boto3.resource("dynamodb", region_name=args.region).Table(args.table)
    written = load(table, items)
    print(f"Wrote {written} items to {args.table}: {dict(sorted(counts.items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
