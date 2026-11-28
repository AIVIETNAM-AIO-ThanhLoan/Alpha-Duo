from __future__ import annotations

from typing import TYPE_CHECKING

import boto3

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


def open_table(name: str) -> Table:
    """Region comes from AWS_REGION, which Lambda sets; no network call here."""
    return boto3.resource("dynamodb").Table(name)
