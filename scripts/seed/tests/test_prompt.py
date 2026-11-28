"""Giữ đúng cách tách prompt v1: khối luật cố định không có chỗ trống nào."""

import re

from ..__main__ import SCRIPTS_DIR

PROMPT = (SCRIPTS_DIR.parent / "backend/app/prompts/system_v1.md").read_text("utf-8")
MARKER = "<!-- user-block -->"
PLACEHOLDERS = {
    "serious",
    "display_name",
    "addressing",
    "humor_level",
    "emoji_rule",
    "slang_rule",
    "typical_phrases",
}


def content() -> str:
    """Phần gửi cho model: sau dòng '---' đầu tiên đứng riêng."""
    return PROMPT.split("\n---\n", 1)[1]


def test_prompt_splits_into_static_and_user_blocks() -> None:
    assert content().count(MARKER) == 1
    static, user = content().split(MARKER)
    assert not re.findall(r"\{\w+\}", static)
    assert set(re.findall(r"\{(\w+)\}", user)) == PLACEHOLDERS


def test_user_profile_block_is_in_user_part() -> None:
    user = content().split(MARKER)[1]
    assert user.count("<user_profile>") == 1 and user.count("</user_profile>") == 1
