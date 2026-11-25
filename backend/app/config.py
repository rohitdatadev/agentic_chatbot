import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY", "")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://syngenta@localhost:5432/chatbot_db")
    # Model configuration
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
    EMBEDDING_DIMENSION: int = 768
    TEMPERATURE: float = 0.7
    
    # Memory and context window settings
    SUMMARIZE_THRESHOLD: int = 10
    RECENT_MESSAGES_WINDOW: int = 6
    SIMILARITY_THRESHOLD: float = 0.65
    MAX_RETRIEVED_HISTORICAL_MESSAGES: int = 3
    
    # PII Masking and Privacy Settings
    ENABLE_PII_MASKING: bool = os.getenv("ENABLE_PII_MASKING", "true").lower() in ("true", "1", "yes")
    PII_SCORE_THRESHOLD: float = float(os.getenv("PII_SCORE_THRESHOLD", "0.40"))
    PII_GLINER_MODEL: str = os.getenv("PII_GLINER_MODEL", "fastino/gliner2-privacy-filter-PII-multi")

settings = Settings()

if not settings.GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY is missing in your .env file.")
