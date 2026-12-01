"""Builds the chat LanguageModel from settings: DeepSeek first with Bedrock as backup, or
Bedrock alone. No network calls happen here."""

import logging

from app.adapters.bedrock.converse import BedrockConverseModel, make_client
from app.adapters.deepseek.chat import DeepSeekChatModel, make_transport
from app.application.fallback import FallbackModel
from app.application.llm import LanguageModel
from app.config import BedrockSettings, DeepSeekSettings

logger = logging.getLogger(__name__)


def bedrock_model(bedrock: BedrockSettings) -> BedrockConverseModel:
    return BedrockConverseModel(make_client(bedrock.region), bedrock.model_id, bedrock.max_tokens)


def deepseek_model(deepseek: DeepSeekSettings) -> DeepSeekChatModel:
    send = make_transport(
        deepseek.api_key.get_secret_value(), deepseek.base_url, deepseek.timeout_seconds
    )
    return DeepSeekChatModel(send, deepseek.model_id, deepseek.max_tokens, deepseek.temperature)


def build_model(
    provider: str, bedrock: BedrockSettings, deepseek: DeepSeekSettings
) -> LanguageModel:
    backup = bedrock_model(bedrock)
    if provider == "bedrock":
        logger.info("llm_setup primary=bedrock model=%s", bedrock.model_id)
        return backup
    if not deepseek.api_key.get_secret_value():
        logger.warning("llm_setup DEEPSEEK_API_KEY is empty, using bedrock only")
        return backup
    logger.info(
        "llm_setup primary=deepseek model=%s backup=bedrock model=%s",
        deepseek.model_id,
        bedrock.model_id,
    )
    return FallbackModel(deepseek_model(deepseek), backup, "deepseek", "bedrock")
