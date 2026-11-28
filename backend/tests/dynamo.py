"""A moto-backed ViBan table with the same keys as template.yaml. No AWS calls."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING

import boto3
import pytest
from moto import mock_aws

from tests.seed_data import SCRIPTS_DIR

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

REGION = "ap-southeast-1"


def put_seed_items(table: Table) -> None:
    items = json.loads((SCRIPTS_DIR / "seed-data.json").read_text(encoding="utf-8"))
    with table.batch_writer() as batch:
        for item in items:
            batch.put_item(Item=item)


@contextmanager
def moto_table(monkeypatch: pytest.MonkeyPatch, name: str = "ViBan") -> Iterator[Table]:
    for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(key, "testing")
    with mock_aws():
        table = boto3.resource("dynamodb", region_name=REGION).create_table(
            TableName=name,
            KeySchema=[
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "PK", "AttributeType": "S"},
                {"AttributeName": "SK", "AttributeType": "S"},
            ],
            ProvisionedThroughput={"ReadCapacityUnits": 5, "WriteCapacityUnits": 5},
        )
        yield table
