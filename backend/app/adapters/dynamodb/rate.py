"""RateCounter on DynamoDB: one atomic conditional UpdateItem per window."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import TYPE_CHECKING

from botocore.exceptions import ClientError

from app.adapters.dynamodb.keys import user_pk

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


class DynamoRateCounter:
    def __init__(self, table: Table, user_id: str) -> None:
        self._table = table
        self._pk = user_pk(user_id)

    def _hit(self, window: str, limit: int, expires_at: datetime) -> bool:
        try:
            self._table.update_item(
                Key={"PK": self._pk, "SK": f"RATE#{window}"},
                UpdateExpression=(
                    "SET hits = if_not_exists(hits, :zero) + :one,"
                    " expiresAt = :expires, entityType = :type"
                ),
                ConditionExpression="attribute_not_exists(hits) OR hits < :limit",
                ExpressionAttributeValues={
                    ":zero": 0,
                    ":one": 1,
                    ":limit": limit,
                    ":expires": int(expires_at.timestamp()),
                    ":type": "RATE",
                },
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return False
            raise
        return True

    async def hit(self, window: str, limit: int, expires_at: datetime) -> bool:
        return await asyncio.to_thread(self._hit, window, limit, expires_at)
