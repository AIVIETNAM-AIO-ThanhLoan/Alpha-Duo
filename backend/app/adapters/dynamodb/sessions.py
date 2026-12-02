"""SessionStore on DynamoDB: one SESSION#<hash> record per token, removed by the table TTL."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.application.ports import SessionRecord

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

SK = "SESSION"


def _key(token_hash: str) -> dict[str, str]:
    # Its own partition, outside USER#: a token is looked up before the user is known.
    return {"PK": f"SESSION#{token_hash}", "SK": SK}


class DynamoSessionStore:
    def __init__(self, table: Table) -> None:
        self._table = table

    def _create(
        self, token_hash: str, user_id: str, created_at: datetime, expires_at: datetime
    ) -> None:
        self._table.put_item(
            Item={
                **_key(token_hash),
                "entityType": "SESSION",
                "userId": user_id,
                "createdAt": created_at.isoformat(),
                "expiresAt": int(expires_at.timestamp()),
            },
            ConditionExpression="attribute_not_exists(PK)",
        )

    def _find(self, token_hash: str) -> SessionRecord | None:
        item = self._table.get_item(Key=_key(token_hash), ConsistentRead=True).get("Item")
        if item is None:
            return None
        user_id, expires = item.get("userId"), item.get("expiresAt")
        if not isinstance(user_id, str) or expires is None:
            return None
        return SessionRecord(user_id, datetime.fromtimestamp(int(str(expires)), UTC))

    async def create(
        self, token_hash: str, user_id: str, created_at: datetime, expires_at: datetime
    ) -> None:
        await asyncio.to_thread(self._create, token_hash, user_id, created_at, expires_at)

    async def find(self, token_hash: str) -> SessionRecord | None:
        return await asyncio.to_thread(self._find, token_hash)
