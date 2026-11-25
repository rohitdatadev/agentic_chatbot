import os
from pathlib import Path
from typing import Any, Dict, Optional
from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

# Initialize Jinja2 environment configured for prompt generation
_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
)

def render_prompt(template_name: str, **context: Any) -> str:
    """
    Renders a Jinja2 prompt template with the provided context dictionary.
    
    Args:
        template_name: Template filename (e.g. 'system_prompt.j2')
        **context: Keyword arguments passed to the template.
        
    Returns:
        Rendered string with trimmed whitespace.
    """
    if not template_name.endswith((".j2", ".jinja", ".jinja2")):
        template_name = f"{template_name}.j2"
    template = _env.get_template(template_name)
    return template.render(**context).strip()

def get_system_prompt(
    facts: Optional[list] = None,
    summary: Optional[str] = None,
    retrieved_turns: Optional[list] = None
) -> str:
    """Helper to render the multi-tier hybrid chat system prompt."""
    return render_prompt(
        "system_prompt.j2",
        facts=facts or [],
        summary=summary or "",
        retrieved_turns=retrieved_turns or []
    )

def get_fact_extraction_prompt() -> str:
    """Helper to render the structured fact extraction system prompt."""
    return render_prompt("fact_extraction.j2")

def get_summary_system_prompt() -> str:
    """Helper to render the rolling summarizer system prompt."""
    return render_prompt("summary_system.j2")

def get_summary_user_prompt(older_text: str, existing_summary: Optional[str] = None) -> str:
    """Helper to render the message input for rolling summarization."""
    return render_prompt(
        "summary_user.j2",
        older_text=older_text,
        existing_summary=existing_summary or ""
    )

def get_titling_prompt(user_prompt: str, assistant_reply: str) -> str:
    """Helper to render the auto-titling prompt."""
    return render_prompt(
        "titling.j2",
        user_prompt=user_prompt,
        assistant_reply=assistant_reply
    )

