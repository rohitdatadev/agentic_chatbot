from typing import Optional
from langchain_core.runnables import RunnableConfig


def deanonymize_text(text: str, vault_map: Optional[dict[str, str]]) -> str:
    """Restores <ENTITY_N> placeholders in tool arguments when PII masking is enabled."""
    if not text or not vault_map:
        return text
    resolved = text
    for placeholder, original in vault_map.items():
        resolved = resolved.replace(placeholder, original)
    return resolved


def resolve_tool_text(text: str, config: Optional[RunnableConfig]) -> str:
    """Extracts vault_map from RunnableConfig and resolves any masked placeholders."""
    if not text or not config:
        return text
    vault_map = config.get("configurable", {}).get("vault_map")
    return deanonymize_text(text, vault_map)
