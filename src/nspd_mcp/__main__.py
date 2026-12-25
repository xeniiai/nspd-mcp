"""Entry point for nspd-mcp MCP server.

Usage:
    python -m nspd_mcp                          # stdio transport (default)
    python -m nspd_mcp --transport sse          # Server-Sent Events
    python -m nspd_mcp --transport http         # Streamable HTTP
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from nspd_mcp import __version__
from nspd_mcp.server import logger, server


def main() -> None:
    """Start the nspd-mcp MCP server with configurable transport."""
    parser = argparse.ArgumentParser(
        description="nspd-mcp — MCP server for Russian National Spatial Data System (НСПД)",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "http"],
        default=None,  # None = use env var or default
        help=(
            "MCP server transport protocol. "
            "stdio (default for desktop agents), "
            "sse (Server-Sent Events for web interfaces), "
            "http (Streamable HTTP for cloud deployments). "
            "Can also be set via PYNSPD_TRANSPORT env var."
        ),
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port for SSE or HTTP transport (default: 8000).",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=None,
        help="Host to bind for SSE or HTTP transport (default: 0.0.0.0).",
    )
    args = parser.parse_args()

    # Print experimental warning banner to stderr
    print(
        "\n"
        f"nspd-mcp v{__version__} — EXPERIMENTAL RESEARCH PROTOTYPE\n"
        "MCP server for Russian National Spatial Data System (https://nspd.gov.ru)\n"
        "NOT FOR PRODUCTION USE\n"
        "Do NOT use for automated decision-making about real estate.\n"
        "Data may be incomplete, outdated, or temporarily unavailable.\n",
        file=sys.stderr,
        flush=True,
    )

    # Determine transport: CLI arg > env var > default
    transport = args.transport or os.environ.get("PYNSPD_TRANSPORT", "stdio")
    os.environ["PYNSPD_TRANSPORT"] = transport

    if transport == "stdio":
        logger.info("Starting server with stdio transport")
        server.run()
    elif transport in ("sse", "http"):
        host = args.host or "0.0.0.0"
        port = args.port or 8000
        logger.info(
            "Starting server with %s transport on %s:%d",
            transport,
            host,
            port,
        )
        asyncio.run(server.run_http_async(host=host, port=port, transport=transport))
    else:
        logger.critical("Unsupported transport: %s", transport)


if __name__ == "__main__":
    main()
