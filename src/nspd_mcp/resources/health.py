"""nspd://health resource — operational health endpoint.

Provides agents with a URI-addressable health check resource.
"""

from __future__ import annotations

import os

from fastmcp import FastMCP

from nspd_mcp import __version__ as nspd_version
from nspd_mcp.infrastructure.helpers import get_context
from nspd_mcp.infrastructure.results import json as _json

DEFAULT_HEALTH_CN = "77:01:0001001:1018"


async def health_resource_impl() -> str:
    """Get server and NSPD API health status."""
    app = get_context()
    health_cn = os.environ.get("NSPD_HEALTH_CHECK_CN", DEFAULT_HEALTH_CN)

    health_info = {
        "status": "healthy",
        "version": nspd_version,
        "startup_time": app.startup_time,
        "layers_loaded": len(app.layers),
        "nspd": {
            "reachable": False,
            "check_cadastral_number": health_cn,
            "found": False,
        },
    }

    try:
        feat = await app.client.find(health_cn)
        health_info["nspd"]["reachable"] = True
        health_info["nspd"]["found"] = feat is not None
        if feat is None:
            health_info["status"] = "degraded"
    except Exception as exc:
        health_info["status"] = "degraded"
        health_info["nspd"]["error"] = str(exc)

    return _json(health_info)


def register(server: FastMCP) -> None:
    """Register the health resource with the server."""
    server.resource(
        uri="nspd://health",
        name="Server Health",
        description=(
            "Get current server health status and layer count. Use this to check if the "
            "server is operating normally before making queries."
        ),
        mime_type="application/json",
    )(health_resource_impl)
