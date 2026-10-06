from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os

class Settings(BaseSettings):
    APP_NAME: str = "AI Resume Builder & Tracker"
    DATABASE_TYPE: str = "sqlite"  # "sqlite" or "mysql"
    SQLITE_PATH: str = "./data/resume_tracker.db"
    MYSQL_URL: Optional[str] = None  # e.g., mysql+pymysql://root:password@localhost:3306/resume_tracker
    
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    DEFAULT_MODEL: str = "llama3.2:3b"
    PARSER_MODEL: Optional[str] = "llama3.2:3b"
    ANALYZER_MODEL: Optional[str] = "llama3.2:3b"
    TAILOR_MODEL: Optional[str] = "llama3.2:3b"
    EDITOR_MODEL: Optional[str] = "llama3.2:3b"
    LLM_TEMPERATURE: float = 0.2
    LLM_TIMEOUT: int = 120
    
    LLM_PROVIDER: str = "ollama"  # "ollama" or "gemini"
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-1.5-flash"
    
    GITHUB_CLIENT_ID: Optional[str] = None
    GITHUB_CLIENT_SECRET: Optional[str] = None
    GITHUB_ACCESS_TOKEN: Optional[str] = None

    @property
    def active_database_url(self) -> str:
        if self.DATABASE_TYPE.lower() == "mysql" and self.MYSQL_URL:
            return self.MYSQL_URL
        backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        db_path = self.SQLITE_PATH
        if not os.path.isabs(db_path):
            candidate = os.path.join(backend_dir, "data", os.path.basename(db_path))
            db_path = candidate
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        return f"sqlite:///{os.path.abspath(db_path)}"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
