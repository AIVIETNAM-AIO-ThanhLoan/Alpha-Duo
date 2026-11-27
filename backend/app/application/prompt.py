"""Fill the system prompt template (backend/app/prompts/system_v<N>.md).

Profile text may come from what the user typed, so it is cleaned before it goes into
<user_profile>: no "<", ">" or line breaks, and a length cap, so it cannot close the block.
"""

import re

from app.domain.models import Profile, Tone

MAX_NAME_CHARS = 40
MAX_PHRASES = 5
MAX_PHRASE_CHARS = 30
MAX_FIELD_CHARS = 40

HUMOR_BY_TONE = {Tone.CASUAL: 3, Tone.NEUTRAL: 1, Tone.POLITE: 1}
EMOJI_RULE = {True: "dùng emoji thoải mái", False: "0 đến 1 emoji"}
SLANG_RULE = {True: "được viết tắt, lóng nhẹ", False: "không viết tắt, không lóng"}

_PLACEHOLDER = re.compile(r"\{[a-z_]+\}")
_UNSAFE = re.compile(r"[<>\r\n]")


class PromptTemplateError(Exception):
    """The template does not match what the code fills in."""


def template_body(file_text: str) -> str:
    """Everything after the first line that is exactly '---' (the header is for humans)."""
    lines = file_text.splitlines()
    try:
        start = lines.index("---") + 1
    except ValueError as exc:
        raise PromptTemplateError("prompt file needs a '---' line before the body") from exc
    return "\n".join(lines[start:]).strip()


def clean(value: str, limit: int) -> str:
    return " ".join(_UNSAFE.sub(" ", value).split())[:limit]


def render_system_prompt(template: str, profile: Profile, serious: bool) -> str:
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
    unknown = {m[1:-1] for m in _PLACEHOLDER.findall(template)} - values.keys()
    if unknown:
        raise PromptTemplateError(f"template has unknown placeholders: {sorted(unknown)}")
    # One pass, so text inside a filled value (e.g. "{serious}" typed by a user) is never
    # treated as a placeholder.
    return _PLACEHOLDER.sub(lambda m: values[m[0][1:-1]], template)
