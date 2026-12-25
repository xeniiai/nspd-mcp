"""Spatial search tools: search_at_coordinates.

Uses pynspd's WMS GetFeatureInfo for point searches.
Shared cross-layer search logic lives in ``infrastructure/search.py``.
"""

from __future__ import annotations

from collections import defaultdict

from fastmcp import FastMCP

from nspd_mcp.errors import make_error_response
from nspd_mcp.infrastructure.feature_extractor import extract_feature
from nspd_mcp.infrastructure.helpers import get_context
from nspd_mcp.infrastructure.results import empty, fail, ok
from nspd_mcp.infrastructure.results import json as _json
from nspd_mcp.infrastructure.search import search_across_layers
from nspd_mcp.layer_registry import COORDS_PREFERRED_LAYERS


async def search_at_coordinates_impl(
    latitude: float,
    longitude: float,
    layer_names: list[str] | None = None,
    human_readable: bool = True,
    limit: int = 20,
) -> str:
    """Search for real estate objects at geographic coordinates."""
    app = get_context()

    if not (-90 <= latitude <= 90):
        return _json(
            make_error_response(
                -32602,
                "Invalid latitude",
                f"Latitude must be between -90 and 90, got {latitude}",
            )
        )
    if not (-180 <= longitude <= 180):
        return _json(
            make_error_response(
                -32602,
                "Invalid longitude",
                f"Longitude must be between -180 and 180, got {longitude}",
            )
        )

    try:
        search_result = await search_across_layers(
            app,
            layer_names,
            COORDS_PREFERRED_LAYERS,
            search_fn=lambda cls: app.client.search_at_coords(latitude, longitude, cls),
            limit=limit,
        )
    except Exception as exc:
        return fail(
            exc,
            not_found_payload={
                "query": {"latitude": latitude, "longitude": longitude},
                "items": [],
                "total_found": 0,
                "layer_counts": {},
            },
        )

    features = search_result.features
    if not features:
        payload = {
            "query": {"latitude": latitude, "longitude": longitude},
            "partial": search_result.partial,
        }
        if search_result.failed_layers:
            payload["failed_layers"] = search_result.failed_layers
        return empty(payload)

    items = []
    layer_counts: dict[str, int] = defaultdict(int)
    for feat in features:
        item = extract_feature(feat, human_readable=human_readable, include_coordinates=True)
        items.append(item)
        layer_counts[item["layer_name"]] += 1

    result = {
        "items": items,
        "total_found": len(features),
        "layer_counts": dict(layer_counts),
        "query": {"latitude": latitude, "longitude": longitude},
        "partial": search_result.partial,
    }
    if search_result.failed_layers:
        result["failed_layers"] = search_result.failed_layers
    return ok(result)


def register(server: FastMCP) -> None:
    """Register search_at_coordinates tool with the server."""
    server.tool(
        name="search_at_coordinates",
        description=(
            "Search for real estate objects at geographic coordinates (lat/lng). "
            "Returns all features that intersect or contain the given point."
            "\n\n"
            "WHEN TO USE:"
            "\n- You have GPS coordinates (lat/lng) and want to find what's at that location"
            "\n- You need to identify properties, buildings, or land plots at a point"
            "\n\n"
            "PARAMETERS:"
            "\n- latitude: WGS84 latitude (-90 to 90)"
            "\n- longitude: WGS84 longitude (-180 to 180)"
            "\n- layer_names: Optional list of layer names to narrow the search"
            "\n\n"
            "RETURNS: JSON with items[]: cadastral_number, address, area, layer, coords."
            "\nEmpty items = nothing found at those coordinates."
        ),
    )(search_at_coordinates_impl)
