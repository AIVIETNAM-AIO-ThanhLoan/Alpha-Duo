import json
from pathlib import Path

import pytest

from tests.dynamo import REGION, moto_table
from tools.load_seed import SeedError, load, main, read_seed

EXPECTED_COUNTS = {"PROFILE": 3, "RECUR": 14, "REMIND": 12, "TX": 123, "CONV": 3, "MSG": 22}


def test_seed_file_has_all_177_items() -> None:
    items, counts = read_seed()

    assert len(items) == 177
    assert dict(counts) == EXPECTED_COUNTS


def test_all_items_are_written(monkeypatch: pytest.MonkeyPatch) -> None:
    with moto_table(monkeypatch) as table:
        written = load(table, read_seed()[0])

        assert written == 177
        assert table.scan(Select="COUNT")["Count"] == 177  # Scan only in tests, never in app


def test_main_loads_into_the_named_table(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with moto_table(monkeypatch, name="ViBan-dev") as table:
        assert main(["--region", REGION, "--table", "ViBan-dev"]) == 0

        assert table.scan(Select="COUNT")["Count"] == 177
    assert "Wrote 177 items to ViBan-dev" in capsys.readouterr().out


def test_bad_record_is_rejected_before_anything_is_written(tmp_path: Path) -> None:
    items, _ = read_seed()
    broken = [*items, {"PK": "USER#minh", "SK": "RECUR#x", "entityType": "RECUR"}]
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(broken), encoding="utf-8")

    with pytest.raises(KeyError):
        read_seed(path)


def test_unknown_entity_type_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "seed.json"
    path.write_text(json.dumps([{"PK": "USER#a", "SK": "X#1", "entityType": "ALERT"}]))

    with pytest.raises(SeedError, match="ALERT"):
        read_seed(path)
