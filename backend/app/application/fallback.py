"""A LanguageModel that uses a primary model and falls back to a backup when it fails.

After a primary failure the primary is skipped for `cooldown_seconds`, so a provider that
is down or slow does not cost every later model call its full timeout first.
"""

import logging
import time
from collections.abc import Callable, Sequence

from app.application.llm import LanguageModel, LanguageModelError, LlmReply, ToolSpec, Turn

logger = logging.getLogger(__name__)

DEFAULT_COOLDOWN_SECONDS = 60.0


class FallbackModel:
    def __init__(
        self,
        primary: LanguageModel,
        backup: LanguageModel,
        primary_name: str,
        backup_name: str,
        cooldown_seconds: float = DEFAULT_COOLDOWN_SECONDS,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._primary = primary
        self._backup = backup
        self._primary_name = primary_name
        self._backup_name = backup_name
        self._cooldown = cooldown_seconds
        self._now = now
        self._skip_primary_until = float("-inf")

    async def converse(
        self, system: Sequence[str], turns: Sequence[Turn], tools: Sequence[ToolSpec]
    ) -> LlmReply:
        if self._now() >= self._skip_primary_until:
            try:
                reply = await self._primary.converse(system, turns, tools)
            except LanguageModelError as exc:
                self._skip_primary_until = self._now() + self._cooldown
                logger.warning(
                    "llm_fallback from=%s to=%s reason=%s",
                    self._primary_name,
                    self._backup_name,
                    type(exc).__name__,
                )
            else:
                logger.info("llm_provider name=%s", self._primary_name)
                return reply
        reply = await self._backup.converse(system, turns, tools)
        logger.info("llm_provider name=%s", self._backup_name)
        return reply
