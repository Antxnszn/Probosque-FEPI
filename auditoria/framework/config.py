import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    frontend_url: str = os.getenv("AUDIT_FRONTEND_URL", "http://127.0.0.1:5173")
    backend_url: str = os.getenv("AUDIT_BACKEND_URL", "http://127.0.0.1:8000")
    firefox_binary: str = os.getenv("AUDIT_FIREFOX_BINARY", "/Applications/Firefox Developer Edition.app/Contents/MacOS/firefox")
    headless: bool = os.getenv("AUDIT_HEADLESS", "1") == "1"
    database_url: str = os.getenv("AUDIT_DATABASE_URL", "")
    output: Path = Path(os.getenv("AUDIT_OUTPUT", "resultados"))
