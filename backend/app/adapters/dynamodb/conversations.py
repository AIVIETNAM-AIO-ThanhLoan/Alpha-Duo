"""ConversationStore on DynamoDB (CONV and MSG records, docs/data-model.md 2.5)."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import TYPE_CHECKING

from boto3.dynamodb.conditions import Key

from app.adapters.dynamodb.keys import conv_sk, msg_prefix, user_pk
from app.application.ports import StoredMessage

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

# Keys never get overwritten: a clash is a bug to surface, not data to lose.
_NEW_KEY_ONLY = "attribute_not_exists(SK)"


def iso_ms(moment: datetime) -> str:
    """Millisecond timestamps keep a reply after its question (data-model 2.5 note)."""
    return moment.isoformat(timespec="milliseconds")


class DynamoConversationStore:
    def __init__(self, table: Table, user_id: str) -> None:
        self._table = table
        self._pk = user_pk(user_id)

    async def exists(self, conversation_id: str) -> bool:
        response = await asyncio.to_thread(
            self._table.get_item, Key={"PK": self._pk, "SK": conv_sk(conversation_id)}
        )
        return "Item" in response

    async def create(self, conversation_id: str, title: str, created_at: datetime) -> None:
        item = {
            "PK": self._pk,
            "SK": conv_sk(conversation_id),
            "entityType": "CONV",
            "convId": conversation_id,
            "title": title,
            "createdAt": iso_ms(created_at),
        }
        await asyncio.to_thread(self._table.put_item, Item=item, ConditionExpression=_NEW_KEY_ONLY)

    def _query_recent(self, conversation_id: str, limit: int) -> list[StoredMessage]:
        response = self._table.query(
            KeyConditionExpression=Key("PK").eq(self._pk)
            & Key("SK").begins_with(msg_prefix(conversation_id)),
            ScanIndexForward=False,
            Limit=limit,
        )
        newest_first = [
            StoredMessage(
                role="assistant" if item["role"] == "assistant" else "user",
                content=str(item["content"]),
                created_at=datetime.fromisoformat(str(item["createdAt"])),
            )
            for item in response["Items"]
        ]
        return newest_first[::-1]

    async def recent(self, conversation_id: str, limit: int) -> list[StoredMessage]:
        return await asyncio.to_thread(self._query_recent, conversation_id, limit)

    async def append(self, conversation_id: str, message: StoredMessage) -> None:
        created = iso_ms(message.created_at)
        item = {
            "PK": self._pk,
            "SK": f"{msg_prefix(conversation_id)}{created}",
            "entityType": "MSG",
            "convId": conversation_id,
            "createdAt": created,
            "role": message.role,
            "content": message.content,
        }
        await asyncio.to_thread(self._table.put_item, Item=item, ConditionExpression=_NEW_KEY_ONLY)
