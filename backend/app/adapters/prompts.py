from pathlib import Path

from app.application.prompt import PromptTemplate, PromptTemplateError, parse_template

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"


def read_system_prompt(version: str) -> PromptTemplate:
    """Parsed prompts/system_<version>.md; read once at startup."""
    if not version.isalnum():
        raise PromptTemplateError("prompt version must be alphanumeric, e.g. 'v1'")
    return parse_template((PROMPTS_DIR / f"system_{version}.md").read_text(encoding="utf-8"))
