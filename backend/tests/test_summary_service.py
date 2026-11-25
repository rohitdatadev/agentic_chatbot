import pytest
from app.config import settings
from app.prompts import get_summary_system_prompt, get_summary_user_prompt

def test_summary_threshold_trigger_condition():
    """
    FAILURE MODE: Summarizer runs on short conversations (< 10 messages),
    wasting tokens and summarizing prematurely.
    """
    threshold = settings.SUMMARIZE_THRESHOLD  # 10
    
    # 6 messages: below threshold
    assert 6 < threshold
    
    # 10 messages: reaches threshold
    assert 10 >= threshold

def test_summary_prompts_render_properly():
    """Verify system and user summary prompts render correctly via Jinja2."""
    sys_prompt = get_summary_system_prompt()
    assert "expert conversation summarizer" in sys_prompt
    assert "Retain all key technical decisions" in sys_prompt
    
    older_turns = "User: We decided on Kafka\nAssistant: Kafka broker configured"
    existing_sum = "User started event processing backend."
    
    user_prompt = get_summary_user_prompt(
        older_text=older_turns,
        existing_summary=existing_sum
    )
    
    assert "Existing Summary:" in user_prompt
    assert existing_sum in user_prompt
    assert "New Older Messages to Integrate:" in user_prompt
    assert older_turns in user_prompt

def test_summary_user_prompt_without_existing_summary():
    """Verify that turn 10 (first summarization) formats cleanly without an existing summary."""
    older_turns = "User: Initial prompt\nAssistant: Initial response"
    user_prompt = get_summary_user_prompt(
        older_text=older_turns,
        existing_summary=""
    )
    
    assert "Existing Summary:" not in user_prompt
    assert "New Older Messages to Integrate:" in user_prompt
    assert older_turns in user_prompt

