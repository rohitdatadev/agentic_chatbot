import os
import sys
from pathlib import Path
import pytest

# Add backend directory to sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

@pytest.fixture
def sample_vault_mapping():
    return {
        "<PERSON_1>": "Rohit Sharma",
        "<EMAIL_ADDRESS_1>": "rohit.sharma@example.com",
        "<PHONE_NUMBER_1>": "9876543210",
        "<IP_ADDRESS_1>": "192.168.1.100"
    }

@pytest.fixture
def sample_active_facts():
    return [
        {"category": "constraint", "key": "db_policy", "value": "Must use PostgreSQL with pgvector, NEVER use MongoDB"},
        {"category": "decision", "key": "backend_stack", "value": "FastAPI with async psycopg pool"},
        {"category": "preference", "key": "caching_layer", "value": "Redis for session and token caching with 1h TTL"}
    ]

@pytest.fixture
def sample_recent_messages():
    return [
        {"role": "user", "content": "How should we design the events table?"},
        {"role": "assistant", "content": "We should use UUID for id, TIMESTAMPTZ for timestamp, and JSONB for payload."},
        {"role": "user", "content": "What indexes should we add?"},
        {"role": "assistant", "content": "Add a B-tree index on timestamp and a GIN index on payload."},
        {"role": "user", "content": "Does this align with our database policy?"},
        {"role": "assistant", "content": "Yes, it uses PostgreSQL as required by your constraints."}
    ]

