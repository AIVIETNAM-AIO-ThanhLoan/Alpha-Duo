from pathlib import Path

from app.application.prompt import PromptTemplateError, template_body

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"


def read_system_prompt(version: str) -> str:
    """Template body of prompts/system_<version>.md; read once at startup."""
    if not version.isalnum():
        raise PromptTemplateError("prompt version must be alphanumeric, e.g. 'v1'")
    return template_body((PROMPTS_DIR / f"system_{version}.md").read_text(encoding="utf-8"))
