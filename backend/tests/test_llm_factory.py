import pytest
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from app.config import settings
from app.services.llm_factory import get_chat_model


def test_get_chat_model_google(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "google")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", "test-google-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-2.5-flash")

    llm = get_chat_model()
    assert isinstance(llm, ChatGoogleGenerativeAI)
    assert llm.model == "gemini-2.5-flash"


def test_get_chat_model_portkey(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "portkey")
    monkeypatch.setattr(settings, "PORTKEY_API_KEY", "test-portkey-key")
    monkeypatch.setattr(settings, "PORTKEY_MODEL", "@strands-decider-2b-aifoundry-euc1-001/gpt-image-2.6-flare")
    monkeypatch.setattr(settings, "PORTKEY_BASE_URL", "https://api.portkey.ai/v1")

    llm = get_chat_model()
    assert isinstance(llm, ChatOpenAI)
    assert llm.model_name == "@strands-decider-2b-aifoundry-euc1-001/gpt-image-2.6-flare"
    assert llm.openai_api_base == "https://api.portkey.ai/v1"
    assert llm.default_headers["x-portkey-api-key"] == "test-portkey-key"


def test_get_chat_model_per_call_override(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "google")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", "test-google-key")
    monkeypatch.setattr(settings, "PORTKEY_API_KEY", "test-portkey-key")

    llm = get_chat_model(provider="portkey", model="@custom-slug/custom-model", temperature=0.2)
    assert isinstance(llm, ChatOpenAI)
    assert llm.model_name == "@custom-slug/custom-model"
    assert llm.temperature == 0.2


def test_get_chat_model_invalid_provider():
    with pytest.raises(ValueError, match="Unsupported LLM provider"):
        get_chat_model(provider="unknown-provider")
