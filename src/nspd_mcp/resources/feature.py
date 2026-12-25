"""nspd://feature/{cadastral_number} resource.

Provides agents with a URI-addressable resource for quick feature lookups.
Uses the shared ``get_feature_data()`` business logic directly (no JSON
round-trip — the tool implementation serializes separately).
"""

from __future__ import annotations

from fastmcp import FastMCP

from nspd_mcp.infrastructure.results import json as _json
from nspd_mcp.tools.feature_tools import get_feature_data
from nspd_mcp.types import CADASTRAL_RE


async def feature_resource_impl(cadastral_number: str) -> str:
    """Get feature details by cadastral number (cached resource).

    Calls the shared ``get_feature_data()`` for data, then restructures
    the response for the resource URI interface (flatter, no raw_properties).
    """
    if not CADASTRAL_RE.match(cadastral_number):
        return _json(
            {
                "found": False,
                "cadastral_number": cadastral_number,
                "error": "Invalid cadastral number format. Expected XX:XX:XXXXXX:XXXX",
            }
        )

    try:
        data = await get_feature_data(
            cadastral_number=cadastral_number,
            human_readable=True,
        )
    except Exception as exc:
        from nspd_mcp.infrastructure.results import fail

        return fail(exc, not_found_payload={"found": False, "cadastral_number": cadastral_number})

    # Restructure for the resource interface:
    # Resource consumers expect a simpler shape than the tool
    if not data.get("found"):
        return _json(
            {
                "found": False,
                "cadastral_number": cadastral_number,
            }
        )

    feature = data.get("feature", {})
    human_props = data.get("raw_human_readable") or data.get("raw_properties") or {}

    return _json(
        {
            "found": True,
            "cadastral_number": cadastral_number,
            "feature": {
                **feature,
                "properties": human_props,
            },
        }
    )


def register(server: FastMCP) -> None:
    """Register the feature resource with the server."""
    server.resource(
        uri="nspd://feature/{cadastral_number}",
        name="Feature by Cadastral Number",
        description=(
            "Get detailed information about a real estate object by its cadastral number. "
            "Returns JSON with feature details including address, area, category, and properties. "
            "Use this resource to quickly look up a property when you have its cadastral number."
        ),
        mime_type="application/json",
    )(feature_resource_impl)
