"""Runtime configuration, read from environment variables (see .env.example)."""
import os
from dataclasses import dataclass, field
from urllib.parse import quote


def _database_url() -> str:
    """ISRIP_DATABASE_URL wins. Otherwise, inside Docker, build the Postgres URL from parts so that
    passwords containing symbols such as @ # / : % work (they are URL-escaped here)."""
    if os.getenv("ISRIP_DATABASE_URL"):
        return os.environ["ISRIP_DATABASE_URL"]
    host = os.getenv("ISRIP_DB_HOST")
    if host:
        user = os.getenv("POSTGRES_USER", "isrip")
        pw = os.getenv("POSTGRES_PASSWORD") or "isrip-local-only"
        name = os.getenv("POSTGRES_DB", "isrip")
        return f"postgresql+psycopg://{quote(user, safe='')}:{quote(pw, safe='')}@{host}:5432/{quote(name, safe='')}"
    return "sqlite:///./isrip.db"


def _bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    return default if v is None else v.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    database_url: str = field(default_factory=_database_url)
    secret_key: str = field(default_factory=lambda: os.getenv("ISRIP_SECRET_KEY", "dev-only-change-me"))
    token_minutes: int = field(default_factory=lambda: int(os.getenv("ISRIP_TOKEN_MINUTES", "480")))
    cors_origins: list[str] = field(default_factory=lambda: os.getenv(
        "ISRIP_CORS_ORIGINS", "http://localhost:3000").split(","))
    # Crawler politeness
    user_agent: str = field(default_factory=lambda: os.getenv(
        "ISRIP_USER_AGENT", "ISRIP-ResearchDirectoryBot/0.1 (+https://example.invalid/isrip-bot)"))
    # Politeness floor: never less than 5 s between requests to one host, whatever the env says.
    crawl_delay_seconds: float = field(default_factory=lambda: max(5.0, float(os.getenv("ISRIP_CRAWL_DELAY", "5"))))
    crawl_timeout_seconds: float = field(default_factory=lambda: float(os.getenv("ISRIP_CRAWL_TIMEOUT", "30")))
    crawl_max_pages_default: int = field(default_factory=lambda: int(os.getenv("ISRIP_CRAWL_MAX_PAGES", "200")))
    crawl_max_bytes: int = field(default_factory=lambda: int(os.getenv("ISRIP_CRAWL_MAX_BYTES", str(8 * 1024 * 1024))))
    snapshot_dir: str = field(default_factory=lambda: os.getenv("ISRIP_SNAPSHOT_DIR", "./snapshots"))
    # AI extraction (optional). Without a key the heuristic extractor is used.
    anthropic_model: str = field(default_factory=lambda: os.getenv("ISRIP_LLM_MODEL", "claude-opus-5-5"))
    llm_enabled: bool = field(default_factory=lambda: _bool("ISRIP_LLM_ENABLED", bool(os.getenv("ANTHROPIC_API_KEY"))))
    # Exports
    export_row_limit: int = field(default_factory=lambda: int(os.getenv("ISRIP_EXPORT_ROW_LIMIT", "5000")))
    # First admin (created on startup if no users exist)
    bootstrap_admin_email: str = field(default_factory=lambda: os.getenv("ISRIP_ADMIN_EMAIL", "admin@isrip.local"))
    bootstrap_admin_password: str = field(default_factory=lambda: os.getenv("ISRIP_ADMIN_PASSWORD", "change-me-now"))


settings = Settings()
