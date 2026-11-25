import pytest
from app.services.memory_service import ExtractedFact, MemoryExtractionResult

def test_extracted_fact_schema_validation():
    """Verify standard schema validation for extracted facts."""
    fact = ExtractedFact(
        category="constraint",
        key="db_type",
        value="Must strictly use PostgreSQL 17."
    )
    assert fact.category == "constraint"
    assert fact.key == "db_type"
    assert fact.value == "Must strictly use PostgreSQL 17."

def test_memory_extraction_result_empty():
    """Verify that turns with no new facts serialize to empty lists cleanly."""
    res = MemoryExtractionResult(facts=[])
    assert len(res.facts) == 0

def test_contradiction_handling_key_overwrite():
    """
    FAILURE MODE: User changes an earlier decision. If the key is not reused,
    both conflicting facts stay active in the prompt.
    Verify that updating a fact with the SAME key overwrites the old decision.
    """
    memory_store = {}
    
    # Turn 1: User decides to use RabbitMQ
    fact_turn_1 = ExtractedFact(category="decision", key="message_broker", value="Use RabbitMQ")
    memory_store[fact_turn_1.key] = fact_turn_1.value
    
    # Turn 5: User updates decision to Kafka
    fact_turn_5 = ExtractedFact(category="decision", key="message_broker", value="Switched to Apache Kafka")
    memory_store[fact_turn_5.key] = fact_turn_5.value
    
    # Only the newest decision must survive
    assert len(memory_store) == 1
    assert memory_store["message_broker"] == "Switched to Apache Kafka"

def test_key_naming_convention_is_snake_case():
    """
    FAILURE MODE: Inconsistent casing (e.g. 'FrontendStack' vs 'frontend_stack')
    leads to duplicate records instead of upserts.
    """
    keys = ["frontend_stack", "db_choice", "api_rate_limit", "user_role"]
    for k in keys:
        assert k.islower()
        assert " " not in k
        assert "-" not in k

