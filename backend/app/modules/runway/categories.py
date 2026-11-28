"""Spending categories in tie-break order, with the label shown to users.

Same codes and names as docs/data-model.md section 5. `income` is left out: only
expenses are ranked.
"""

CATEGORY_LABELS: dict[str, str] = {
    "food": "Ăn uống",
    "transport": "Di chuyển",
    "shopping": "Mua sắm",
    "bills": "Hoá đơn",
    "entertainment": "Giải trí",
    "health": "Sức khoẻ",
    "family": "Gia đình",
    "other": "Khác",
}
UNKNOWN_LABEL = CATEGORY_LABELS["other"]
PRIORITY = tuple(CATEGORY_LABELS)


def label_for(code: str) -> str:
    return CATEGORY_LABELS.get(code, UNKNOWN_LABEL)
