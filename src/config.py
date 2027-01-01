"""Configuration and path helpers for Aruba ClearPass L3 Copilot."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # Graceful fallback before `pip install -r requirements.txt`
    def load_dotenv(dotenv_path: Path | str | None = None, **_: object) -> bool:
        if not dotenv_path:
            return False
        p = Path(dotenv_path)
        if not p.is_file():
            return False
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))
        return True

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

KB_DIR = BASE_DIR / "knowledge_base"
OFFICIAL_DOCS_DIR = KB_DIR / "official_docs"
RUNBOOKS_DIR = KB_DIR / "runbooks"
FIELD_NOTES_DIR = KB_DIR / "field_notes"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "clearpass_kb.sqlite"

SUPPORTED_VERSIONS = ("6.14", "6.12", "6.11", "all")
SUPPORTED_HYPERVISORS = ("all", "vmware", "hyperv", "kvm", "nutanix", "aws", "azure", "hardware")
SUPPORTED_EXTENSIONS = {".md", ".markdown", ".txt", ".pdf", ".html", ".htm", ".json"}


def ensure_directories() -> None:
    """Ensure all required knowledge base and data directories exist."""
    for version in ("6.11", "6.12", "6.14"):
        (OFFICIAL_DOCS_DIR / version).mkdir(parents=True, exist_ok=True)
    RUNBOOKS_DIR.mkdir(parents=True, exist_ok=True)
    FIELD_NOTES_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    gemini_embed_model: str = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001").strip()
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    openai_embed_model: str = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small").strip()
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "").strip()
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514").strip()
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.1:8b").strip()
    top_k_results: int = int(os.getenv("TOP_K_RESULTS", "8"))
    max_chunk_chars: int = int(os.getenv("MAX_CHUNK_CHARS", "1800"))
    chunk_overlap_chars: int = int(os.getenv("CHUNK_OVERLAP_CHARS", "200"))
    sanitize_domains: tuple[str, ...] = tuple(
        d.strip().lower()
        for d in os.getenv("SANITIZE_DOMAINS", "").split(",")
        if d.strip()
    )

    def active_llm_provider(self) -> str:
        """Resolve which LLM provider will actually be used."""
        p = self.llm_provider
        if p == "retrieval_only":
            return "retrieval_only"
        if p == "gemini" and self.gemini_api_key:
            return "gemini"
        if p == "openai" and self.openai_api_key:
            return "openai"
        if p == "anthropic" and self.anthropic_api_key:
            return "anthropic"
        if p == "ollama" and self.ollama_model:
            return "ollama"
        if p == "auto":
            if self.gemini_api_key:
                return "gemini"
            if self.openai_api_key:
                return "openai"
            if self.anthropic_api_key:
                return "anthropic"
            return "retrieval_only"
        return "retrieval_only"

    def active_embed_provider(self) -> str | None:
        """Return dense embedding provider if an API key is configured."""
        if self.gemini_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        return None


def get_settings() -> Settings:
    """Reload settings dynamically from current environment."""
    return Settings(
        llm_provider=os.getenv("LLM_PROVIDER", "auto").strip().lower(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        gemini_embed_model=os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        openai_embed_model=os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small").strip(),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514").strip(),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/"),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.1:8b").strip(),
        top_k_results=int(os.getenv("TOP_K_RESULTS", "8")),
        max_chunk_chars=int(os.getenv("MAX_CHUNK_CHARS", "1800")),
        chunk_overlap_chars=int(os.getenv("CHUNK_OVERLAP_CHARS", "200")),
        sanitize_domains=tuple(
            d.strip().lower()
            for d in os.getenv("SANITIZE_DOMAINS", "").split(",")
            if d.strip()
        ),
    )
