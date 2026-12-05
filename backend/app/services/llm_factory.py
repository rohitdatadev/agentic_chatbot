from typing import Optional
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from portkey_ai import Portkey, createHeaders
from app.config import settings


def get_portkey_client(api_key: Optional[str] = None, virtual_key: Optional[str] = None, config: Optional[str] = None) -> Portkey:
    """
    Returns a direct portkey_ai.Portkey client for raw completions/responses calls.
    """
    key = api_key or settings.PORTKEY_API_KEY
    if not key:
        raise ValueError("PORTKEY_API_KEY is not configured.")
    kwargs = {"api_key": key}
    if settings.PORTKEY_PROVIDER:
        kwargs["provider"] = settings.PORTKEY_PROVIDER
    if settings.PORTKEY_BASE_URL:
        kwargs["base_url"] = settings.PORTKEY_BASE_URL
    if virtual_key or settings.PORTKEY_VIRTUAL_KEY:
        kwargs["virtual_key"] = virtual_key or settings.PORTKEY_VIRTUAL_KEY
    if config or settings.PORTKEY_CONFIG:
        kwargs["config"] = config or settings.PORTKEY_CONFIG
    return Portkey(**kwargs)


def get_chat_model(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
) -> BaseChatModel:
    """
    Factory returning a LangChain BaseChatModel for the chosen provider ('google' or 'portkey').
    Defaults to settings.LLM_PROVIDER when provider is not explicitly specified.
    """
    chosen_provider = (provider or settings.LLM_PROVIDER).strip().lower()
    temp = settings.TEMPERATURE if temperature is None else temperature

    if chosen_provider == "portkey":
        if not settings.PORTKEY_API_KEY:
            raise ValueError("PORTKEY_API_KEY is missing in your .env file.")
        chosen_model = model or settings.PORTKEY_MODEL
        if not chosen_model:
            raise ValueError("PORTKEY_MODEL is missing (e.g. '@provider-slug/model-name').")

        header_kwargs = {"api_key": settings.PORTKEY_API_KEY}
        if settings.PORTKEY_PROVIDER:
            header_kwargs["provider"] = settings.PORTKEY_PROVIDER
        if settings.PORTKEY_VIRTUAL_KEY:
            header_kwargs["virtual_key"] = settings.PORTKEY_VIRTUAL_KEY
        if settings.PORTKEY_CONFIG:
            header_kwargs["config"] = settings.PORTKEY_CONFIG

        return ChatOpenAI(
            model=chosen_model,
            temperature=temp,
            api_key="portkey-proxy",
            base_url=settings.PORTKEY_BASE_URL,
            default_headers=createHeaders(**header_kwargs),
        )

    if chosen_provider == "google":
        if not settings.GOOGLE_API_KEY:
            raise ValueError("GOOGLE_API_KEY is missing in your .env file.")
        return ChatGoogleGenerativeAI(
            model=model or settings.GEMINI_MODEL,
            temperature=temp,
            api_key=settings.GOOGLE_API_KEY,
        )

    raise ValueError(f"Unsupported LLM provider '{chosen_provider}'. Expected 'google' or 'portkey'.")
