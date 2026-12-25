"""Server settings loaded from environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configuration for the NSPD MCP server.

    All settings are configurable via environment variables with PYNSPD_ prefix.
    Example:
        export PYNSPD_CLIENT_TIMEOUT=60
        export PYNSPD_PROXY=http://proxy:8080
    """

    # ── NSPD API client ───────────────────────────────────────────────────

    client_timeout: int = 30
    """HTTP client timeout in seconds for NSPD API requests."""

    client_retries: int = 5
    """Number of retry attempts on failed NSPD API requests."""

    cache_path: str = "./.nspd_cache"
    """Directory path for caching NSPD API responses.

    Created automatically on server start if it doesn't exist.
    Cached data expires after 24 hours (feature data) or 7 days (layer listings).
    """

    cache_ttl: int = 86400
    """Cache TTL in seconds (default 24h)."""

    proxy: str | None = None
    """Optional HTTP/HTTPS proxy URL for NSPD API requests.

    Example: http://proxy.example.com:8080
    """

    # ── Stale cache fallback ─────────────────────────────────────────────

    stale_cache_ttl: int = 604800
    """Reserved for a future stale-cache fallback. Currently unused: hishel
    expires entries after ``cache_ttl`` and does not serve stale responses."""

    # ── Iterative polygon search ───────────────────────────────

    iterative_max_calls: int = 50
    """Maximum number of sub-iterations for auto-splitting polygon search.
    Prevents runaway API calls when searching very large areas."""

    iterative_max_levels: int = 3
    """Maximum recursion depth for iterative polygon subdivision.
    3 levels = up to 4^3 = 64 sub-quadrants in the worst case."""

    # ── Logging ────────────────────────────────────────────────

    log_format: str = "json"
    """Log output format: 'json' for structured JSON logging (log aggregators),
    'console' for human-readable colored output."""

    log_level: str = "INFO"
    """Logging level: DEBUG, INFO, WARNING, ERROR, CRITICAL."""

    # ── Transport ──────────────────────────────────────────────

    transport: str = "stdio"
    """MCP server transport: 'stdio', 'sse', or 'http'.
    stdio — standard input/output (default, for desktop agents)
    sse — Server-Sent Events (for web-based agent interfaces)
    http — Streamable HTTP (for scalable cloud deployments)"""

    model_config = {
        "env_prefix": "PYNSPD_",
        "env_nested_delimiter": "__",
    }
