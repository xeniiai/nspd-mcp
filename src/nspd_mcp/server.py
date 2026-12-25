"""
╔══════════════════════════════════════════════════════════════════╗
║  nspd-mcp — MCP server for Russian National Spatial Data System  ║
║                                                                  ║
║  NOT for production use or automated decision-making.            ║
╚══════════════════════════════════════════════════════════════════╝
"""

from __future__ import annotations

import asyncio as _asyncio
import json as _json
import logging as _logging
import os as _os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastmcp import FastMCP

from nspd_mcp import __version__ as nspd_version
from nspd_mcp.infrastructure import NspdContext
from nspd_mcp.prompts import register_prompts
from nspd_mcp.resources import register_resources
from nspd_mcp.settings import Settings
from nspd_mcp.tools import register_tools


class _JsonFormatter(_logging.Formatter):
    """Structured JSON log formatter for log aggregators.

    Outputs each log record as a single JSON line:
    {"timestamp": "...", "level": "INFO", "logger": "...", "message": "..."}

    Supports extra fields passed via logger.info("msg", extra={"key": "val"}).
    """

    def format(self, record: _logging.LogRecord) -> str:
        from datetime import datetime as _dt

        ts = _dt.fromtimestamp(record.created).strftime("%Y-%m-%dT%H:%M:%S.")
        ts += f"{int(record.msecs):03d}Z"
        log_entry = {
            "timestamp": ts,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extras = {
            k: v
            for k, v in record.__dict__.items()
            if k
            not in (
                "args",
                "asctime",
                "created",
                "exc_info",
                "exc_text",
                "filename",
                "funcName",
                "levelname",
                "levelno",
                "lineno",
                "message",
                "module",
                "msecs",
                "msg",
                "name",
                "pathname",
                "process",
                "processName",
                "relativeCreated",
                "stack_info",
                "thread",
                "threadName",
            )
        }
        if extras:
            log_entry["data"] = extras
        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = self.formatException(record.exc_info)
        return _json.dumps(log_entry, ensure_ascii=False)


_log_level = _os.environ.get("PYNSPD_LOG_LEVEL", "INFO").upper()
_log_format = _os.environ.get("PYNSPD_LOG_FORMAT", "json").lower()

_log_handler = _logging.StreamHandler()
_log_handler.setLevel(_log_level)

if _log_format == "json":
    _log_handler.setFormatter(_JsonFormatter())
else:
    _log_handler.setFormatter(
        _logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )

_logging.basicConfig(
    level=_log_level,
    handlers=[_log_handler],
    force=True,
)
logger = _logging.getLogger("nspd-mcp")


# ── Lifespan ───────────────────────────────────────────────────────────────


@asynccontextmanager
async def server_lifespan(server: FastMCP) -> AsyncIterator[NspdContext]:
    """FastMCP lifespan: initializes and cleans up the NSPD client.

    Creates the context with client, cache, and layer registry.
    All resources are cleaned up on shutdown.
    """
    settings = Settings()
    context = NspdContext.from_settings(settings)

    logger.info(
        "Server configuration",
        extra={
            "timeout": settings.client_timeout,
            "retries": settings.client_retries,
            "cache": settings.cache_path,
            "proxy": settings.proxy or "none",
            "iterative_search": (
                f"{settings.iterative_max_calls}calls/{settings.iterative_max_levels}levels"
            ),
            "transport": settings.transport,
        },
    )

    # Background health check — don't block startup (opencode has a 30s init timeout)
    async def _background_health_check() -> None:
        health_cn = _os.environ.get("NSPD_HEALTH_CHECK_CN", "77:01:0001001:1018")
        try:
            health_feat = await context.client.find(health_cn)
            if health_feat is not None:
                logger.info("Health check passed: %s found in NSPD", health_cn)
            else:
                logger.warning(
                    "Health check: %s not found in NSPD (server will still start)",
                    health_cn,
                )
        except Exception as hc_exc:
            logger.warning("Health check failed (server will still start): %s", hc_exc)

    task = _asyncio.create_task(_background_health_check())

    try:
        yield context
    finally:
        task.cancel()
        await context.close()
        logger.info("Server shut down.")


# ── Server Instance ────────────────────────────────────────────────────────

server = FastMCP(
    "nspd-mcp",
    instructions=(
        "MCP server for the Russian National Spatial Data System (НСПД, https://nspd.gov.ru). "
        "Provides tools to search for real estate objects (land plots, buildings, "
        "cadastral blocks) by cadastral number, text query, or geographic coordinates, "
        "retrieve detailed property information, and explore available data layers."
        "\n\n"
        "⚠️ EXPERIMENTAL RESEARCH PROTOTYPE — data may be incomplete or outdated. "
        "Do NOT use for automated decision-making about real estate transactions."
        "\n\n"
        "Start with `search_objects` to find a feature, then use "
        "`get_feature_details` for additional information tabs. "
        "For spatial queries, use `search_at_coordinates` or `search_in_polygon`. "
        "Use `nspd://layers` resource to discover available layers."
        "\nFor guided analysis, use the `analyze_land_plot` prompt."
    ),
    lifespan=server_lifespan,
    version=nspd_version,
)

# ── Register tools, resources, and prompts ─────────────────────────────────
register_tools(server)
register_resources(server)
register_prompts(server)
