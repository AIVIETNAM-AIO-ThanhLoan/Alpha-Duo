"""RecurringWriter on DynamoDB. Every write is conditional and pinned to one user's PK.

Deleting only marks the record inactive, so the app needs no DeleteItem permission.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import TYPE_CHECKING

from botocore.exceptions import ClientError

from app.adapters.dynamodb.items import schedule_attributes
from app.adapters.dynamodb.keys import RECUR_PREFIX, user_pk
from app.application.ports import ReminderNotFoundError
from app.domain.models import ExpenseKind, RecurringExpense

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table

_IS_ACTIVE = "(attribute_not_exists(active) OR active = :true)"


def _condition_failed(exc: ClientError) -> bool:
    return exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException"


class DynamoRecurringWriter:
    def __init__(self, table: Table, user_id: str) -> None:
        self._table = table
        self._pk = user_pk(user_id)

    def _key(self, recur_id: str) -> dict[str, str]:
        return {"PK": self._pk, "SK": f"{RECUR_PREFIX}{recur_id}"}

    def _create(self, e: RecurringExpense) -> None:
        item = {
            **self._key(e.recur_id),
            "entityType": "RECUR",
            "recurId": e.recur_id,
            "name": e.name,
            "amount": e.amount,
            "cycle": e.cycle.value,
            "category": e.category,
            "active": True,
            **schedule_attributes(e),
            # Written only when not the default, so stored "pay" records keep their old shape.
            **({"kind": e.kind.value} if e.kind is not ExpenseKind.PAY else {}),
        }
        try:
            self._table.put_item(Item=item, ConditionExpression="attribute_not_exists(SK)")
        except ClientError as exc:
            if _condition_failed(exc):  # same requestId reused after its reminder was deleted
                raise ReminderNotFoundError(e.recur_id) from exc
            raise

    def _update(self, before: RecurringExpense, after: RecurringExpense) -> None:
        wanted = {"name": after.name, "amount": after.amount, **schedule_attributes(after)}
        current = {"name": before.name, "amount": before.amount, **schedule_attributes(before)}
        changed = {k: v for k, v in wanted.items() if current.get(k) != v}
        if not changed:
            return
        try:
            self._table.update_item(
                Key=self._key(before.recur_id),
                UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in changed),
                ConditionExpression=f"attribute_exists(SK) AND {_IS_ACTIVE}",
                ExpressionAttributeNames={f"#{k}": k for k in changed},
                ExpressionAttributeValues={
                    ":true": True,
                    **{f":{k}": v for k, v in changed.items()},
                },
            )
        except ClientError as exc:
            if _condition_failed(exc):
                raise ReminderNotFoundError(before.recur_id) from exc
            raise

    def _deactivate(self, recur_id: str, request_id: str, expires_at: datetime | None) -> None:
        values: dict[str, str | int | bool] = {":true": True, ":false": False, ":req": request_id}
        update = "SET active = :false, deletedBy = :req"
        if expires_at is not None:
            update += ", expiresAt = :expires"
            values[":expires"] = int(expires_at.timestamp())
        try:
            self._table.update_item(
                Key=self._key(recur_id),
                UpdateExpression=update,
                # deletedBy: rerunning the request that deleted it succeeds instead of 404.
                ConditionExpression=f"attribute_exists(SK) AND ({_IS_ACTIVE} OR deletedBy = :req)",
                ExpressionAttributeValues=values,
            )
        except ClientError as exc:
            if _condition_failed(exc):
                raise ReminderNotFoundError(recur_id) from exc
            raise

    async def create(self, expense: RecurringExpense) -> None:
        await asyncio.to_thread(self._create, expense)

    async def update(self, before: RecurringExpense, after: RecurringExpense) -> None:
        await asyncio.to_thread(self._update, before, after)

    async def deactivate(self, recur_id: str, request_id: str, expires_at: datetime | None) -> None:
        await asyncio.to_thread(self._deactivate, recur_id, request_id, expires_at)
