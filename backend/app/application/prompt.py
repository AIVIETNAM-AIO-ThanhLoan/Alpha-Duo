"""Fill the system prompt template (backend/app/prompts/system_v<N>.md).

The file is sent as two system blocks (see its header): a static rules block, identical for
every user and request, and a user block with the {placeholders}. HTML comments and "---"
lines are never sent.

Profile text may come from what the user typed, so it is cleaned before it goes into
<user_profile>: no "<", ">" or line breaks, and a length cap, so it cannot close the block.
"""

import re
from dataclasses import dataclass

from app.domain.models import Profile, Tone

USER_BLOCK_MARKER = "<!-- user-block -->"
MAX_NAME_CHARS = 40
MAX_PHRASES = 5
MAX_PHRASE_CHARS = 30
MAX_FIELD_CHARS = 40

HUMOR_BY_TONE = {Tone.CASUAL: 3, Tone.NEUTRAL: 1, Tone.POLITE: 1}
EMOJI_RULE = {True: "dùng emoji thoải mái", False: "0 đến 1 emoji"}
SLANG_RULE = {
    True: "giọng Gen Z vui, lóng nhẹ nhưng viết đủ chữ, không viết tắt (ko, k, r, đc, hong)",
    False: "không viết tắt, không lóng",
}

_PLACEHOLDER = re.compile(r"\{[a-z_]+\}")
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_UNSAFE = re.compile(r"[<>\r\n]")


class PromptTemplateError(Exception):
    """The template does not match what the code fills in."""


@dataclass(frozen=True, slots=True)
class PromptTemplate:
    static: str
    user: str


@dataclass(frozen=True, slots=True)
class SystemPrompt:
    """Two system blocks: rules first (same for everyone), then this user's data."""

    static: str
    user: str

    @property
    def blocks(self) -> tuple[str, str]:
        return (self.static, self.user)


def _sendable(text: str) -> str:
    text = _COMMENT.sub("", text)
    return "\n".join(line for line in text.splitlines() if line.strip() != "---").strip()


def parse_template(file_text: str) -> PromptTemplate:
    # The header comment above the first "---" line mentions the marker itself, so the
    # body is taken first, the same way scripts/seed/tests/test_prompt.py reads it.
    lines = file_text.splitlines()
    if "---" not in lines:
        raise PromptTemplateError("prompt file needs a '---' line after its header")
    body = "\n".join(lines[lines.index("---") + 1 :])
    if body.count(USER_BLOCK_MARKER) != 1:
        raise PromptTemplateError(f"prompt body needs exactly one {USER_BLOCK_MARKER} line")
    static, user = (_sendable(part) for part in body.split(USER_BLOCK_MARKER))
    if _PLACEHOLDER.search(static):
        raise PromptTemplateError("the static block must not contain placeholders")
    return PromptTemplate(static, user)


def clean(value: str, limit: int) -> str:
    return " ".join(_UNSAFE.sub(" ", value).split())[:limit]


def render_system_prompt(template: PromptTemplate, profile: Profile, serious: bool) -> SystemPrompt:
    style = profile.style
    phrases = [clean(p, MAX_PHRASE_CHARS) for p in style.typical_phrases[:MAX_PHRASES]]
    values = {
        "display_name": clean(profile.display_name, MAX_NAME_CHARS),
        "addressing": clean(style.addressing, MAX_FIELD_CHARS),
        "humor_level": str(HUMOR_BY_TONE[style.tone]),
        "emoji_rule": EMOJI_RULE[style.uses_emoji],
        "slang_rule": SLANG_RULE[style.uses_abbreviations],
        "typical_phrases": ", ".join(p for p in phrases if p) or "(không có)",
        "serious": "true" if serious else "false",
    }
    unknown = {m[1:-1] for m in _PLACEHOLDER.findall(template.user)} - values.keys()
    if unknown:
        raise PromptTemplateError(f"template has unknown placeholders: {sorted(unknown)}")
    # One pass, so text inside a filled value (e.g. "{serious}" typed by a user) is never
    # treated as a placeholder.
    user = _PLACEHOLDER.sub(lambda m: values[m[0][1:-1]], template.user)
    return SystemPrompt(template.static, user)
