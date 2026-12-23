from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv_file(env_path: Path) -> None:
    """Load key=value pairs from .env without overriding explicit environment variables."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class Settings:
    db_path: Path
    max_pdf_mb: int
    max_pdf_pages: int
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_timeout_sec: int

    @property
    def max_pdf_bytes(self) -> int:
        return self.max_pdf_mb * 1024 * 1024

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_base_url and self.llm_api_key and self.llm_model)

    def public_summary(self) -> dict[str, object]:
        """Return non-sensitive runtime configuration for health and UI display."""
        return {
            "mode": "llm" if self.llm_enabled else "offline",
            "llm_configured": self.llm_enabled,
            "llm_model": self.llm_model if self.llm_enabled else None,
            "max_pdf_mb": self.max_pdf_mb,
            "max_pdf_pages": self.max_pdf_pages,
        }


def load_settings(env_file: Path | None = None) -> Settings:
    _load_dotenv_file(env_file or (BASE_DIR / ".env"))

    raw_db = os.environ.get("PAPERLENS_DB_PATH", "data/paperlens.db").strip()
    db_path = Path(raw_db)
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    def _int_env(name: str, default: int, minimum: int = 1) -> int:
        try:
            value = int(os.environ.get(name, str(default)).strip())
            return max(minimum, value)
        except ValueError:
            return default

    return Settings(
        db_path=db_path,
        max_pdf_mb=_int_env("PAPERLENS_MAX_PDF_MB", 10),
        max_pdf_pages=_int_env("PAPERLENS_MAX_PDF_PAGES", 60),
        llm_base_url=os.environ.get("PAPERLENS_LLM_BASE_URL", "").strip(),
        llm_api_key=os.environ.get("PAPERLENS_LLM_API_KEY", "").strip(),
        llm_model=os.environ.get("PAPERLENS_LLM_MODEL", "").strip(),
        llm_timeout_sec=_int_env("PAPERLENS_LLM_TIMEOUT_SEC", 25, minimum=3),
    )
