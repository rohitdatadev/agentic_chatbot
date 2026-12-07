import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "google").lower()
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY", "")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://syngenta@localhost:5432/chatbot_db")
    # Model configuration
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
    EMBEDDING_DIMENSION: int = 768
    TEMPERATURE: float = 0.7

    # Portkey AI Gateway configuration
    PORTKEY_API_KEY: str = os.getenv("PORTKEY_API_KEY", "")
    PORTKEY_PROVIDER: str = os.getenv("PORTKEY_PROVIDER", "@vertexai-aifoundry-global-001")
    PORTKEY_MODEL: str = os.getenv("PORTKEY_MODEL", "gemini-3.5-flash")
    PORTKEY_BASE_URL: str = os.getenv("PORTKEY_BASE_URL", "").strip() or "https://portkey.syngenta.com/v1"
    PORTKEY_VIRTUAL_KEY: str = os.getenv("PORTKEY_VIRTUAL_KEY", "")
    PORTKEY_CONFIG: str = os.getenv("PORTKEY_CONFIG", "")
    
    # Memory and context window settings
    ENABLE_EMBEDDING_MEMORY: bool = os.getenv("ENABLE_EMBEDDING_MEMORY", "false").lower() in ("true", "1", "yes")
    SUMMARIZE_THRESHOLD: int = 10
    RECENT_MESSAGES_WINDOW: int = 6
    SIMILARITY_THRESHOLD: float = 0.65
    MAX_RETRIEVED_HISTORICAL_MESSAGES: int = 3
    
    # PII Masking and Privacy Settings
    ENABLE_PII_MASKING: bool = os.getenv("ENABLE_PII_MASKING", "true").lower() in ("true", "1", "yes")
    PII_SCORE_THRESHOLD: float = float(os.getenv("PII_SCORE_THRESHOLD", "0.40"))
    PII_GLINER_MODEL: str = os.getenv("PII_GLINER_MODEL", "fastino/gliner2-privacy-filter-PII-multi")

    # Browser Automation Settings
    BROWSER_PROFILE_DIR: str = os.getenv("BROWSER_PROFILE_DIR", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".browser_profile")))
    BROWSER_HEADLESS: bool = os.getenv("BROWSER_HEADLESS", "false").lower() in ("true", "1", "yes")
    BROWSER_MAX_STEPS: int = int(os.getenv("BROWSER_MAX_STEPS", "25"))

    # Workspace & Security Settings
    WORKSPACE_ROOT: str = os.getenv("WORKSPACE_ROOT", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "workspace")))
    ENABLE_SANDBOX_EXEC: bool = os.getenv("ENABLE_SANDBOX_EXEC", "true").lower() in ("true", "1", "yes")

    # OAuth 2.0 Settings (Integrations)
    OAUTH_REDIRECT_BASE: str = os.getenv("OAUTH_REDIRECT_BASE", "http://localhost:8000").rstrip("/")
    GITHUB_CLIENT_ID: str = os.getenv("GITHUB_CLIENT_ID", "")
    GITHUB_CLIENT_SECRET: str = os.getenv("GITHUB_CLIENT_SECRET", "")
    GOOGLE_OAUTH_CLIENT_ID: str = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
    GOOGLE_OAUTH_CLIENT_SECRET: str = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "")

settings = Settings()

if settings.LLM_PROVIDER == "google" and not settings.GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY is missing in your .env file.")
if settings.LLM_PROVIDER == "portkey" and not settings.PORTKEY_API_KEY:
    raise ValueError("PORTKEY_API_KEY is missing in your .env file.")
