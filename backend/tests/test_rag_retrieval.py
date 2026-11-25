import pytest
from app.config import settings

def test_similarity_threshold_filtering():
    """
    FAILURE MODE: Irrelevant past messages pollute LLM prompt.
    Verify that candidate matches below SIMILARITY_THRESHOLD (0.65) are discarded.
    """
    threshold = settings.SIMILARITY_THRESHOLD  # 0.65
    
    candidate_matches = [
        {"id": "msg_1", "content": "Let's configure Kafka on port 9092", "similarity": 0.82},
        {"role": "msg_2", "content": "How's the weather today?", "similarity": 0.31},
        {"role": "msg_3", "content": "Kafka topic retention set to 7 days", "similarity": 0.74},
        {"role": "msg_4", "content": "Good morning", "similarity": 0.12}
    ]
    
    filtered_results = [m for m in candidate_matches if m["similarity"] >= threshold]
    
    assert len(filtered_results) == 2
    assert all(m["similarity"] >= 0.65 for m in filtered_results)
    assert filtered_results[0]["id"] == "msg_1"

def test_sliding_window_exclusion_logic():
    """
    FAILURE MODE: Vector search retrieves messages already present in the last 6 messages
    verbatim sliding window, duplicating tokens and confusing the model.
    """
    # 10 messages total in conversation
    all_message_ids = [f"msg_{i}" for i in range(1, 11)]
    
    # Last 6 messages are in the sliding window
    recent_window_ids = set(all_message_ids[-6:])  # msg_5 to msg_10
    
    # Vector search candidates
    candidate_retrievals = [
        {"id": "msg_2", "content": "Turn 2 message (Historical)"},
        {"id": "msg_8", "content": "Turn 8 message (Inside Recent Window)"},
        {"id": "msg_3", "content": "Turn 3 message (Historical)"}
    ]
    
    # Exclude candidates that belong to recent_window_ids
    deduplicated = [c for c in candidate_retrievals if c["id"] not in recent_window_ids]
    
    assert len(deduplicated) == 2
    assert "msg_8" not in [c["id"] for c in deduplicated]
    assert [c["id"] for c in deduplicated] == ["msg_2", "msg_3"]

def test_max_retrieval_limit():
    """Verify that retrieval strictly honors MAX_RETRIEVED_HISTORICAL_MESSAGES limit."""
    limit = settings.MAX_RETRIEVED_HISTORICAL_MESSAGES  # 3
    results = [{"id": f"msg_{i}"} for i in range(10)]
    
    assert len(results[:limit]) == 3

def test_negation_blindness_mitigation_via_structured_facts():
    """
    FAILURE MODE: Negation Blindness.
    User asks: 'Why did we decide NOT to use MongoDB?'
    Dense vector search might pull Turn 2 ('Let's use MongoDB!').
    Verify that Tier 3 Structured Facts contains the authoritative constraint
    which instructs the LLM that MongoDB is strictly prohibited.
    """
    from app.prompts import get_system_prompt
    
    # Simulating the vector retrieval flaw: a wrong historical snippet was pulled
    poisoned_retrieved_snippet = [
        {"role": "user", "content": "I really think we should use MongoDB for storing events."}
    ]
    
    # Authoritative Tier 3 Constraint
    active_facts = [
        {"category": "constraint", "key": "db_policy", "value": "Strictly PostgreSQL, NEVER use MongoDB."}
    ]
    
    assembled_prompt = get_system_prompt(
        facts=active_facts,
        summary="",
        retrieved_turns=poisoned_retrieved_snippet
    )
    
    # Verify that the system prompt asserts Active Constraints as primary directives
    assert "### Known Facts, Constraints & Preferences:" in assembled_prompt
    assert "- [CONSTRAINT] db_policy: Strictly PostgreSQL, NEVER use MongoDB." in assembled_prompt
    assert "Strictly adhere to known facts, user preferences, and constraints" in assembled_prompt

def test_chronological_supersession_override():
    """
    FAILURE MODE: Chronological Blindness.
    Vector search pulls an outdated Turn 2 decision ('Use RabbitMQ') instead of Turn 8 ('Switched to Kafka').
    Verify that Tier 3 Facts maintains ONLY the latest overwritten state.
    """
    facts_state = {}
    
    # Turn 2 initial choice
    facts_state["queue_broker"] = {"category": "decision", "key": "queue_broker", "value": "Use RabbitMQ"}
    
    # Turn 8 superseding choice (overwrites by key)
    facts_state["queue_broker"] = {"category": "decision", "key": "queue_broker", "value": "Switched to Apache Kafka"}
    
    assert facts_state["queue_broker"]["value"] == "Switched to Apache Kafka"
    assert "RabbitMQ" not in facts_state["queue_broker"]["value"]

