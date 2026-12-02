"""Key layout of the ViBan table (docs/data-model.md sections 2-3)."""

from datetime import date

PROFILE_SK = "PROFILE"
RECUR_PREFIX = "RECUR#"
REMIND_PREFIX = "REMIND#"
TX_PREFIX = "TX#"
CHALLENGE_PREFIX = "CHALLENGE#"
# "~" sorts after every character used in ISO timestamps and ids (digits, letters, # - + : .),
# so appending it makes a range's upper bound include everything on that day.
RANGE_END = "~"


def user_pk(user_id: str) -> str:
    return f"USER#{user_id}"


def conv_sk(conversation_id: str) -> str:
    return f"CONV#{conversation_id}"


def msg_prefix(conversation_id: str) -> str:
    """Message keys only, so a query never returns the CONV#<id> record itself."""
    return f"CONV#{conversation_id}#MSG#"


def tx_range(start: date, end: date) -> tuple[str, str]:
    """SK bounds for transactions on Vietnam-local days start..end, both inclusive.

    Valid because occurredAt is stored with the +07:00 offset, so the date in the key is
    already the local date.
    """
    return f"{TX_PREFIX}{start.isoformat()}", f"{TX_PREFIX}{end.isoformat()}{RANGE_END}"


def challenge_sk(challenge_id: str) -> str:
    return f"{CHALLENGE_PREFIX}{challenge_id}"


def challenge_day_sk(challenge_id: str, day: date) -> str:
    """Sorts right after its challenge, so one prefix query reads both."""
    return f"{CHALLENGE_PREFIX}{challenge_id}#DAY#{day.isoformat()}"
