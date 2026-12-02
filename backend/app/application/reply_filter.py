"""Last check on the model's reply before it reaches the user.

Models (e.g. Amazon Nova) do not always follow the prompt's form rules, so the ones code
can enforce without touching meaning are enforced here: no emoji when the reply is about money
running out, an overdue payment, or serious mode; no markdown headings; a cap on sentences
and bullets, tighter when the user is in a hurry. Lines with numbers are kept first, so the
key figures (balance, shortfall, overdue payments) are not the ones dropped.
"""

import re

MAX_SENTENCES = 4
MAX_SENTENCES_WITH_NUMBERS = 6
MAX_BULLETS = 3
RUSHED_MAX_SENTENCES = 2

# Escapes in a raw string so the emoji ranges stay readable (re handles \u and \U).
_EMOJI_CHARS = r"\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D"
_EMOJI = re.compile(f"[{_EMOJI_CHARS}]")
# An emoji standing in for a full stop: "nha bạn [emoji] Nhưng mà" must keep the break.
_EMOJI_BETWEEN = re.compile(rf"([^\s.!?…,;:{_EMOJI_CHARS}])[ \t]*[{_EMOJI_CHARS}]+[ \t]*(\w)")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*", re.M)
_BULLET = re.compile(r"^\s*([-*•]|\d+[.)])\s")
_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
_DIGIT = re.compile(r"\d")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.!?…;:])")
# Money running out, a shortfall or an overdue payment: no emoji, whatever the profile says.
_SERIOUS = re.compile(
    r"hết\s+tiền|tiền\s+(sẽ\s+)?hết|thiếu|quá\s+hạn|qua\s+hạn|trễ\s+hạn|chưa\s+(đóng|trả)|cạn|không\s+đủ"
)
# "nhanh nha", "gấp", "lẹ", "tl nhanh"...: the user wants one or two sentences.
_RUSHED = re.compile(r"(?<!\w)(nhanh|gấp|lẹ|vội|nhanh lên|tl nhanh)(?!\w)")


def is_serious(reply: str, serious_mode: bool) -> bool:
    return serious_mode or bool(_SERIOUS.search(reply.lower()))


def _emoji_as_stop(match: re.Match[str]) -> str:
    """An emoji used between two sentences ("nha bạn [emoji] Nhưng mà"): keep the break."""
    before, after = match.group(1), match.group(2)
    return f"{before}. {after}" if after.isupper() else match.group(0)


def strip_emoji(text: str) -> str:
    text = _EMOJI_BETWEEN.sub(_emoji_as_stop, text)
    cleaned = _EMOJI.sub("", text)
    lines = (" ".join(line.split()) for line in cleaned.splitlines())
    # "29/11 😱, trước" would leave "29/11 , trước": close the gap before punctuation.
    return "\n".join(_SPACE_BEFORE_PUNCT.sub(r"\1", line) for line in lines)


def is_rushed(question: str) -> bool:
    return bool(_RUSHED.search(question.lower()))


def _bullet_rank(line: str) -> int:
    """Overdue payments first, then lines with numbers, then the rest."""
    low = line.lower()
    if "quá hạn" in low:
        return 0
    return 1 if _DIGIT.search(line) else 2


def _cap_bullets(lines: list[str]) -> list[str]:
    bullets = [i for i, line in enumerate(lines) if _BULLET.match(line)]
    if len(bullets) <= MAX_BULLETS:
        return lines
    keep = set(sorted(bullets, key=lambda i: (_bullet_rank(lines[i]), i))[:MAX_BULLETS])
    return [line for i, line in enumerate(lines) if i not in bullets or i in keep]


def _limit_sentences(lines: list[str]) -> list[str]:
    kept: list[str] = []
    sentences = 0
    for line in lines:
        if not line.strip() or _BULLET.match(line):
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


def _rushed_answer(text: str) -> str:
    """One or two plain sentences, no bullets: the sentences with numbers win."""
    flat = " ".join(_BULLET.sub("", line).strip() for line in text.splitlines() if line.strip())
    parts = [p for p in _SENTENCE_END.split(flat) if p]
    with_numbers = [i for i, p in enumerate(parts) if _DIGIT.search(p)]
    others = [i for i, p in enumerate(parts) if not _DIGIT.search(p)]
    chosen = sorted((with_numbers + others)[:RUSHED_MAX_SENTENCES])
    return " ".join(parts[i] for i in chosen)


def tidy_reply(reply: str, serious_mode: bool, question: str = "") -> str:
    text = _HEADING.sub("", reply)
    if is_serious(text, serious_mode):
        text = strip_emoji(text)
    if is_rushed(question):
        tidy = _rushed_answer(text)
    else:
        lines = _limit_sentences(_cap_bullets(text.splitlines()))
        tidy = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return tidy or reply.strip()
