"""ChallengeWriter on DynamoDB. Every write is conditional and pinned to one user's PK.

No transactions: each write is safe to repeat on its own, so a rerun after a crash with the
same requestId lands in the same state (see use_rescue).
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime
from typing import TYPE_CHECKING

from botocore.exceptions import ClientError

from app.adapters.dynamodb.keys import challenge_day_sk, challenge_sk, user_pk
from app.application.ports import NoRescueLeftError
from app.domain.challenge import Challenge, ChallengeStatus, DayResult

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


def _condition_failed(exc: ClientError) -> bool:
    return exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException"


class DynamoChallengeWriter:
    def __init__(self, table: Table, user_id: str) -> None:
        self._table = table
        self._pk = user_pk(user_id)

    def _put_new(self, item: dict[str, str | int]) -> None:
        """Put unless the key exists; an existing record (a rerun, or a day already
        checked in) is left as it is."""
        try:
            self._table.put_item(Item=item, ConditionExpression="attribute_not_exists(SK)")
        except ClientError as exc:
            if not _condition_failed(exc):
                raise

    def _create(self, c: Challenge) -> None:
        self._put_new(
            {
                "PK": self._pk,
                "SK": challenge_sk(c.challenge_id),
                "entityType": "CHALLENGE",
                "challengeId": c.challenge_id,
                "title": c.title,
                "keyword": c.keyword,
                "dailyAmount": c.daily_amount,
                # Left out for an open-ended streak.
                **({"targetDays": c.target_days} if c.target_days is not None else {}),
                "startDate": c.start_date.isoformat(),
                "status": c.status.value,
                "rescuesLeft": c.rescues_left,
                "createdAt": c.created_at.isoformat(),
            }
        )

    def _record_day(
        self, challenge_id: str, day: date, result: DayResult, request_id: str, now: datetime
    ) -> None:
        self._put_new(
            {
                "PK": self._pk,
                "SK": challenge_day_sk(challenge_id, day),
                "entityType": "CHALLENGE_DAY",
                "challengeId": challenge_id,
                "day": day.isoformat(),
                "result": result.value,
                "requestId": request_id,
                "createdAt": now.isoformat(),
            }
        )

    def _use_rescue(self, challenge_id: str, day: date) -> None:
        key = {"PK": self._pk, "SK": challenge_sk(challenge_id)}
        try:
            # rescuedDays makes this repeatable: the same day never spends a second rescue.
            self._table.update_item(
                Key=key,
                UpdateExpression="SET rescuesLeft = rescuesLeft - :one ADD rescuedDays :days",
                ConditionExpression=(
                    "#status = :active AND rescuesLeft > :zero AND NOT contains(rescuedDays, :day)"
                ),
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":one": 1,
                    ":zero": 0,
                    ":active": ChallengeStatus.ACTIVE.value,
                    ":day": day.isoformat(),
                    ":days": {day.isoformat()},
                },
            )
        except ClientError as exc:
            if not _condition_failed(exc):
                raise
            item = self._table.get_item(Key=key, ConsistentRead=True).get("Item", {})
            used = item.get("rescuedDays", set())
            if not (isinstance(used, set) and day.isoformat() in used):
                raise NoRescueLeftError(challenge_id) from exc

    def _set_status(self, challenge_id: str, status: ChallengeStatus) -> None:
        try:
            self._table.update_item(
                Key={"PK": self._pk, "SK": challenge_sk(challenge_id)},
                UpdateExpression="SET #status = :new",
                ConditionExpression="#status = :active OR #status = :new",
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":new": status.value,
                    ":active": ChallengeStatus.ACTIVE.value,
                },
            )
        except ClientError as exc:
            if not _condition_failed(exc):
                raise

    async def create(self, challenge: Challenge) -> None:
        await asyncio.to_thread(self._create, challenge)

    async def record_day(
        self, challenge_id: str, day: date, result: DayResult, request_id: str, now: datetime
    ) -> None:
        await asyncio.to_thread(self._record_day, challenge_id, day, result, request_id, now)

    async def use_rescue(self, challenge_id: str, day: date) -> None:
        await asyncio.to_thread(self._use_rescue, challenge_id, day)

    async def set_status(self, challenge_id: str, status: ChallengeStatus) -> None:
        await asyncio.to_thread(self._set_status, challenge_id, status)
