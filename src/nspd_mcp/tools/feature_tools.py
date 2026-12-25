"""Feature lookup tools: get_feature_by_cn and get_feature_details."""

from __future__ import annotations

from fastmcp import FastMCP

from nspd_mcp.errors import format_error, make_error_response
from nspd_mcp.infrastructure.feature_extractor import (
    extract_feature,
    human_properties,
    machine_properties,
    normalize_feature,
)
from nspd_mcp.infrastructure.helpers import get_context
from nspd_mcp.infrastructure.results import fail, ok
from nspd_mcp.infrastructure.results import json as _json
from nspd_mcp.types import CADASTRAL_RE, TAB_MAP


def _validate_cn(cadastral_number: str) -> str | None:
    """Validate cadastral number format. Returns error JSON or None."""
    if not CADASTRAL_RE.match(cadastral_number.strip()):
        return _json(
            make_error_response(
                -32602,
                "Invalid cadastral number",
                f"'{cadastral_number}' is not a valid cadastral number. "
                "Expected format: XX:XX:XXXXXX:XXXX",
            )
        )
    return None


def _not_found(tab_name: str, russian_tab: str, cadastral_number: str) -> dict:
    """Build a not-found result dict for feature details."""
    return {
        "tab_name": tab_name,
        "tab_title": russian_tab,
        "cadastral_number": cadastral_number,
        "found": False,
        "data": None,
        "total_count": 0,
    }


async def get_feature_data(
    cadastral_number: str,
    human_readable: bool = True,
) -> dict:
    """Get feature data as a plain dict (business logic, no JSON wrapper).

    Returns a dict suitable for further processing. Callers that need a
    JSON string should wrap with ``results.ok()`` or ``results.fail()``.

    The dict has keys: found, cadastral_number, feature, raw_properties,
    raw_human_readable.
    """
    app = get_context()
    client = app.client

    cn = cadastral_number.strip()

    try:
        feat = await client.find(cn)
    except Exception as exc:
        mapped = format_error(exc)
        if mapped is None:
            return {
                "found": False,
                "cadastral_number": cn,
                "feature": None,
                "raw_properties": None,
                "raw_human_readable": None,
            }
        raise  # Re-raise real errors for the caller to handle

    if feat is None:
        return {
            "found": False,
            "cadastral_number": cn,
            "feature": None,
            "raw_properties": None,
            "raw_human_readable": None,
        }

    feat = normalize_feature(feat)
    raw_props = machine_properties(feat)
    human_props = human_properties(feat)

    feature_data = extract_feature(
        feat,
        human_readable=human_readable,
        cadastral_fallback=cn,
    )

    return {
        "found": True,
        "cadastral_number": cn,
        "feature": feature_data,
        "raw_properties": raw_props,
        "raw_human_readable": human_props,
    }


async def get_feature_by_cn_impl(
    cadastral_number: str,
    human_readable: bool = True,
) -> str:
    """Look up a feature by cadastral number. Returns JSON string."""
    error = _validate_cn(cadastral_number)
    if error:
        return error

    try:
        data = await get_feature_data(cadastral_number, human_readable)
    except Exception as exc:
        return fail(
            exc,
            not_found_payload={
                "found": False,
                "cadastral_number": cadastral_number.strip(),
                "feature": None,
                "raw_properties": None,
                "raw_human_readable": None,
            },
        )

    return ok(data)


async def get_feature_details_impl(
    cadastral_number: str,
    tab_name: str = "objects",
) -> str:
    """Get additional tab data for a feature."""
    app = get_context()
    client = app.client

    error = _validate_cn(cadastral_number)
    if error:
        return error

    russian_tab = TAB_MAP.get(tab_name)
    if russian_tab is None:
        valid_tabs = ", ".join(TAB_MAP.keys())
        return _json(
            make_error_response(
                -32602,
                "Unknown tab name",
                f"'{tab_name}' is not a valid tab. Available tabs: {valid_tabs}",
            )
        )

    cn = cadastral_number.strip()

    # 1. Find the feature
    try:
        feat = await client.find(cn)
    except Exception as exc:
        return fail(exc, not_found_payload=_not_found(tab_name, russian_tab, cn))

    if feat is None:
        return _json(_not_found(tab_name, russian_tab, cn))

    # 2. Fetch the tab data
    try:
        data = await client.get_tab_data(feat, russian_tab)
    except Exception as exc:
        mapped = format_error(exc)
        if mapped is None:
            # NotFound — not an error, just no data for this tab
            return _json(_not_found(tab_name, russian_tab, cn))
        code, title, details = mapped
        return _json(make_error_response(code, title, details))

    if isinstance(data, list):
        total_count = len(data)
    elif isinstance(data, dict):
        total_count = sum(len(value) if isinstance(value, list) else 1 for value in data.values())
    else:
        total_count = 0

    return ok(
        {
            "tab_name": tab_name,
            "tab_title": russian_tab,
            "cadastral_number": cn,
            "found": True,
            "data": data,
            "total_count": total_count,
        }
    )


def register(server: FastMCP) -> None:
    """Register feature lookup tools with the server."""
    server.tool(
        name="get_feature_by_cn",
        description=(
            "Quick lookup of a real estate object by cadastral number. "
            "Returns detailed properties including address, area, and category."
            "\n\n"
            "WHEN TO USE:"
            "\n- You already know the cadastral number (XX:XX:XXXXXX:XXXX format)"
            "\n- You need a quick overview of a property"
            "\n- For deeper details, use get_feature_details after this"
            "\n\n"
            "RETURNS: JSON with found=true/false, feature details, and raw properties."
            "\nIf found=false, the cadastral number wasn't found in NSPD."
        ),
    )(get_feature_by_cn_impl)

    server.tool(
        name="get_feature_details",
        description=(
            "Get additional information tabs for a feature found by cadastral number. "
            "Each tab provides different supplementary data about the property."
            "\n\n"
            "WHEN TO USE:"
            "\n- After finding a feature with search_objects or get_feature_by_cn"
            "\n- You need land plot parts, permitted uses, linked objects, etc."
            "\n\n"
            "AVAILABLE TABS:"
            "\n- 'land_parts' — Parts of land plot (Части ЗУ)"
            "\n- 'land_links' — Linked land plots (Связанные ЗУ)"
            "\n- 'permission_type' — Permitted use types (Виды разрешенного использования)"
            "\n- 'composition_land' — Unified land composition (Состав ЕЗП)"
            "\n- 'build_parts' — Building/structure parts (Части ОКС)"
            "\n- 'objects' — Associated objects (Объекты)"
            "\n\n"
            "RETURNS: JSON with tab data (structure varies by tab type)."
            "\nIf the cadastral number is not found, returns found=false."
        ),
    )(get_feature_details_impl)
