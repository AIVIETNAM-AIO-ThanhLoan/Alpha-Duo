"""Last check on the model's reply before it reaches the user.

Small models (Amazon Nova Lite) do not always follow the prompt's form rules, so the ones code
can enforce without touching meaning are enforced here: no emoji when the reply is about money
running out, an overdue payment, or serious mode; no markdown headings; a cap on sentences.
Sentences that carry numbers are always kept, so no figure is ever dropped.
"""

import re

MAX_SENTENCES = 4
MAX_SENTENCES_WITH_NUMBERS = 6
MAX_BULLETS = 3

# Escapes in a raw string so the emoji ranges stay readable (re handles \u and \U).
_EMOJI = re.compile(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*", re.M)
_BULLET = re.compile(r"^\s*([-*•]|\d+[.)])\s")
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
_DIGIT = re.compile(r"\d")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.!?…;:])")
# Money running out, a shortfall or an overdue payment: no emoji, whatever the profile says.
_SERIOUS = re.compile(r"hết\s+tiền|tiền\s+(sẽ\s+)?hết|thiếu|quá hạn|cạn|không đủ")


def is_serious(reply: str, serious_mode: bool) -> bool:
    return serious_mode or bool(_SERIOUS.search(reply.lower()))


def strip_emoji(text: str) -> str:
    cleaned = _EMOJI.sub("", text)
    lines = (" ".join(line.split()) for line in cleaned.splitlines())
    # "29/11 😱, trước" would leave "29/11 , trước": close the gap before punctuation.
    return "\n".join(_SPACE_BEFORE_PUNCT.sub(r"\1", line) for line in lines)


def _limit_lines(lines: list[str]) -> list[str]:
    kept: list[str] = []
    sentences = bullets = 0
    for line in lines:
        if not line.strip():
            kept.append(line)
            continue
        if _BULLET.match(line):
            bullets += 1
            if bullets <= MAX_BULLETS or _DIGIT.search(line):
                kept.append(line)
            continue
        parts = [p for p in _SENTENCE_END.split(line.strip()) if p]
        keep = []
        for part in parts:
            sentences += 1
            has_number = bool(_DIGIT.search(part))
            if sentences <= MAX_SENTENCES or (
                has_number and sentences <= MAX_SENTENCES_WITH_NUMBERS
            ):
                keep.append(part)
        if keep:
            kept.append(" ".join(keep))
    return kept


def tidy_reply(reply: str, serious_mode: bool) -> str:
    text = _HEADING.sub("", reply)
    if is_serious(text, serious_mode):
        text = strip_emoji(text)
    lines = _limit_lines(text.splitlines())
    tidy = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return tidy or reply.strip()
