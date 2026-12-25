"""Operations tool: get_server_metrics.

Exposes server configuration, cache stats, and iterative search limits.
"""

from __future__ import annotations

from fastmcp import FastMCP

from nspd_mcp import __version__ as nspd_version
from nspd_mcp.infrastructure.helpers import get_context
from nspd_mcp.infrastructure.results import ok


async def get_server_metrics_impl() -> str:
    """Get server operational metrics."""
    app = get_context()

    metrics = {
        "server": {
            "startup_time": app.startup_time,
            "settings": {
                "client_timeout": app.settings.client_timeout,
                "client_retries": app.settings.client_retries,
                "cache_path": app.settings.cache_path,
                "proxy": bool(app.settings.proxy),
                "log_format": app.settings.log_format,
                "transport": app.settings.transport,
                "cache_ttl": app.settings.cache_ttl,
            },
            "layers_loaded": len(app.layers),
            "version": nspd_version,
        },
        "iterative_search": {
            "max_iterations": app.settings.iterative_max_calls,
            "max_levels": app.settings.iterative_max_levels,
        },
    }

    return ok(metrics)


def register(server: FastMCP) -> None:
    """Register operations tools with the server."""
    server.tool(
        name="get_server_metrics",
        description=(
            "Get server operational metrics and cache statistics."
            "\n\n"
            "WHEN TO USE:"
            "\n- You suspect the server is having connectivity issues"
            "\n\n"
            "RETURNS: JSON with server configuration and iterative search limits."
        ),
    )(get_server_metrics_impl)
