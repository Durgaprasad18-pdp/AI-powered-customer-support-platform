import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_key: str
    model: str
    mode: str

    @classmethod
    def load(cls):
        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
        mode = os.getenv("AGENT_MODE") or ("gemini" if api_key else "demo")
        if mode not in {"gemini", "demo"}:
            raise ValueError("AGENT_MODE must be gemini or demo")
        if mode == "gemini" and not api_key:
            raise ValueError("GEMINI_API_KEY is required in Gemini mode")
        return cls(
            database_url=os.getenv("DATABASE_URL") or "sqlite:///./support.db",
            api_key=api_key,
            model=os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite",
            mode=mode,
        )
