"""FinanceReader on DynamoDB: Query by PK only, never Scan."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from datetime import date
from typing import TYPE_CHECKING

from boto3.dynamodb.conditions import ConditionBase, Key

from app.adapters.dynamodb.items import (
    challenge_day_from_item,
    challenge_from_item,
    profile_from_item,
    recurring_from_item,
    reminder_from_item,
    transaction_from_item,
)
from app.adapters.dynamodb.keys import (
    CHALLENGE_PREFIX,
    PROFILE_SK,
    RECUR_PREFIX,
    REMIND_PREFIX,
    tx_range,
    user_pk,
)
from app.application.ports import ChallengeRecord, ProfileNotFoundError
from app.domain.challenge import ChallengeStatus
from app.domain.models import Profile, RecurringExpense, Reminder, Transaction

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


class DynamoFinanceReader:
    """Read-only and scoped to one user: every query is pinned to that user's PK."""

    def __init__(self, table: Table, user_id: str) -> None:
        self._table = table
        self._user_id = user_id
        self._pk = user_pk(user_id)

    def _query(self, condition: ConditionBase) -> list[Mapping[str, object]]:
        # Consistent: the card and the chat must see a reminder right after it is written.
        response = self._table.query(KeyConditionExpression=condition, ConsistentRead=True)
        items: list[Mapping[str, object]] = list(response["Items"])
        while "LastEvaluatedKey" in response:
            response = self._table.query(
                KeyConditionExpression=condition,
                ConsistentRead=True,
                ExclusiveStartKey=response["LastEvaluatedKey"],
            )
            items.extend(response["Items"])
        return items

    async def _with_prefix(self, prefix: str) -> list[Mapping[str, object]]:
        condition = Key("PK").eq(self._pk) & Key("SK").begins_with(prefix)
        return await asyncio.to_thread(self._query, condition)

    async def get_profile(self) -> Profile:
        response = await asyncio.to_thread(
            self._table.get_item, Key={"PK": self._pk, "SK": PROFILE_SK}
        )
        item = response.get("Item")
        if item is None:
            raise ProfileNotFoundError(self._user_id)
        return profile_from_item(self._user_id, item)

    async def list_recurring(self) -> list[RecurringExpense]:
        return [recurring_from_item(i) for i in await self._with_prefix(RECUR_PREFIX)]

    async def list_reminders(self) -> list[Reminder]:
        return [reminder_from_item(i) for i in await self._with_prefix(REMIND_PREFIX)]

    async def list_transactions(self, start: date, end: date) -> list[Transaction]:
        low, high = tx_range(start, end)
        condition = Key("PK").eq(self._pk) & Key("SK").between(low, high)
        found = [transaction_from_item(i) for i in await asyncio.to_thread(self._query, condition)]
        # Belt and braces: the port promises local dates, whatever offset a record was saved with.
        return [t for t in found if start <= t.local_date <= end]

    async def latest_challenge(self) -> ChallengeRecord | None:
        items = await self._with_prefix(CHALLENGE_PREFIX)
        challenges = [
            challenge_from_item(i)
            for i in items
            if i.get("entityType") == "CHALLENGE" and i.get("status") != ChallengeStatus.STOPPED
        ]
        if not challenges:
            return None
        latest = max(challenges, key=lambda c: c.created_at)
        days = tuple(
            challenge_day_from_item(i)
            for i in items
            if i.get("entityType") == "CHALLENGE_DAY"
            and i.get("challengeId") == latest.challenge_id
        )
        return ChallengeRecord(latest, days)
