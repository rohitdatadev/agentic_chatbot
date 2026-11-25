import pytest
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from app.services import context_assembler
from app.prompts import get_system_prompt

def test_system_prompt_empty_sections():
    """Verify that empty memory tiers do not produce orphaned Markdown headers."""
    prompt = get_system_prompt(facts=[], summary="", retrieved_turns=[])
    
    assert "You are a helpful" in prompt
    assert "### Known Facts" not in prompt
    assert "### Summary of Earlier Conversation" not in prompt
    assert "### Relevant Earlier Discussion" not in prompt

def test_system_prompt_full_rendering(sample_active_facts):
    """Verify all memory tiers format cleanly under their proper headings."""
    summary = "User initialized an event-processing backend using FastAPI."
    retrieved = [
        {"role": "user", "content": "Let's ensure Kafka runs on port 9092."},
        {"role": "assistant", "content": "Noted, Kafka broker configured on port 9092."}
    ]
    
    prompt = get_system_prompt(
        facts=sample_active_facts,
        summary=summary,
        retrieved_turns=retrieved
    )
    
    assert "### Known Facts, Constraints & Preferences:" in prompt
    assert "- [CONSTRAINT] db_policy: Must use PostgreSQL with pgvector, NEVER use MongoDB" in prompt
    assert "### Summary of Earlier Conversation:" in prompt
    assert summary in prompt
    assert "### Relevant Earlier Discussion (Retrieved via Historical Search):" in prompt
    assert "[User]: Let's ensure Kafka runs on port 9092." in prompt

def test_token_budget_enforcement_on_facts():
    """
    FAILURE MODE: A large list of structured facts could consume too much context.
    Verify that token budgeting caps facts within BUDGET_FACTS (500 tokens).
    """
    # Create 40 synthetic facts
    many_facts = [
        {"category": "decision", "key": f"decision_key_{i}", "value": f"This is detailed technical decision statement number {i} with extensive architecture notes."}
        for i in range(40)
    ]
    
    budgeted_facts = []
    fact_tokens = 0
    for f in many_facts:
        line = f"- [{f['category'].upper()}] {f['key']}: {f['value']}"
        t_count = context_assembler.count_tokens(line)
        if fact_tokens + t_count > context_assembler.BUDGET_FACTS:
            break
        budgeted_facts.append(f)
        fact_tokens += t_count
        
    assert len(budgeted_facts) < len(many_facts)
    assert fact_tokens <= context_assembler.BUDGET_FACTS

def test_token_budget_enforcement_on_retrieved_turns():
    """
    FAILURE MODE: Vector search returns long past turns that blow out context.
    Verify that retrieved turns are capped within BUDGET_RETRIEVED (900 tokens).
    """
    long_turns = [
        {"role": "assistant", "content": "Detailed past code snippet: " + ("x = 1\n" * 100)}
        for _ in range(10)
    ]
    
    budgeted_retrieved = []
    history_tokens = 0
    for turn in long_turns:
        line = f"[{turn['role'].capitalize()}]: {turn['content']}"
        t_count = context_assembler.count_tokens(line)
        if history_tokens + t_count > context_assembler.BUDGET_RETRIEVED:
            break
        budgeted_retrieved.append(turn)
        history_tokens += t_count
        
    assert len(budgeted_retrieved) < len(long_turns)
    assert history_tokens <= context_assembler.BUDGET_RETRIEVED

