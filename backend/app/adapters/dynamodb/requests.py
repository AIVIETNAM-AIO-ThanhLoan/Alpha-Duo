"""RequestLedger on DynamoDB: REQ#<requestId> records with a TTL on expiresAt."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import TYPE_CHECKING

from botocore.exceptions import ClientError

from app.adapters.dynamodb.keys import user_pk
from app.application.ports import LedgerEntry

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

# DynamoDB may delete expired items up to ~48 h late, so expiry is also checked here.
_CLAIMABLE = "attribute_not_exists(SK) OR #status = :failed OR expiresAt < :now"
_NAMES = {"#status": "status"}  # "status" is a DynamoDB reserved word


def _epoch(moment: datetime) -> int:
    return int(moment.timestamp())


class DynamoRequestLedger:
    def __init__(self, table: Table, user_id: str) -> None:
        self._table = table
        self._pk = user_pk(user_id)

    def _key(self, request_id: str) -> dict[str, str]:
        return {"PK": self._pk, "SK": f"REQ#{request_id}"}

    def _begin(self, request_id: str, now: datetime, expires_at: datetime) -> LedgerEntry | None:
        item: dict[str, str | int] = {
            **self._key(request_id),
            "entityType": "REQ",
            "status": "pending",
            "expiresAt": _epoch(expires_at),
        }
        try:
            self._table.put_item(
                Item=item,
                ConditionExpression=_CLAIMABLE,
                ExpressionAttributeNames=_NAMES,
                ExpressionAttributeValues={":failed": "failed", ":now": _epoch(now)},
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
                raise
            current = self._table.get_item(Key=self._key(request_id), ConsistentRead=True)["Item"]
            status = str(current["status"])
            return LedgerEntry(
                status="done" if status == "done" else "pending",
                reply=str(current["reply"]) if "reply" in current else None,
                conversation_id=str(current["conversationId"])
                if "conversationId" in current
                else None,
                result=str(current["result"]) if "result" in current else None,
            )
        return None

    async def begin(
        self, request_id: str, now: datetime, expires_at: datetime
    ) -> LedgerEntry | None:
        return await asyncio.to_thread(self._begin, request_id, now, expires_at)

    async def finish(self, request_id: str, reply: str, conversation_id: str) -> None:
        await asyncio.to_thread(
            self._table.update_item,
            Key=self._key(request_id),
            UpdateExpression="SET #status = :done, reply = :reply, conversationId = :conv",
            ExpressionAttributeNames=_NAMES,
            ExpressionAttributeValues={":done": "done", ":reply": reply, ":conv": conversation_id},
        )

    async def finish_with(self, request_id: str, result: str) -> None:
        await asyncio.to_thread(
            self._table.update_item,
            Key=self._key(request_id),
            UpdateExpression="SET #status = :done, #result = :result",
            ExpressionAttributeNames={**_NAMES, "#result": "result"},
            ExpressionAttributeValues={":done": "done", ":result": result},
        )

    async def fail(self, request_id: str) -> None:
        await asyncio.to_thread(
            self._table.update_item,
            Key=self._key(request_id),
            UpdateExpression="SET #status = :failed",
            ExpressionAttributeNames=_NAMES,
            ExpressionAttributeValues={":failed": "failed"},
        )
