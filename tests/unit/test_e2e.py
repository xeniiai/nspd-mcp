"""End-to-end tests for nspd-mcp using FastMCP test client.

These tests use mock the context to avoid requiring live NSPD API access.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from nspd_mcp.server import server
from nspd_mcp.settings import Settings

pytestmark = pytest.mark.asyncio

# ── Fixtures ──────────────────────────────────────────────────────────────


@pytest.fixture
def mock_context():
    """Create a mock NspdContext for testing tool handlers."""
    mock = MagicMock()
    mock.settings = Settings()

    # Mock layers
    mock.layers = {
        "Земельные участки из ЕГРН": MagicMock(),
        "Здания": MagicMock(),
        "Кадастровые кварталы": MagicMock(),
        "Сооружения": MagicMock(),
        "Объекты незавершенного строительства": MagicMock(),
    }

    # Mock client
    mock.client = AsyncMock()
    mock.startup_time = "2026-01-01T00:00:00"

    return mock


# ── Tool Registration Tests ───────────────────────────────────────────────


async def test_server_has_tools():
    """Verify all expected tools are registered."""
    tools = await server.list_tools()
    tool_names = {t.name for t in tools}
    expected = {
        "search_objects",
        "get_feature_by_cn",
        "get_feature_details",
        "search_at_coordinates",
        "search_in_polygon",
        "get_server_metrics",
    }
    assert expected.issubset(tool_names), f"Missing tools: {expected - tool_names}"


async def test_server_has_resources():
    """Verify all expected resources are registered."""
    resources = await server.list_resources()
    resource_uris = {str(r.uri) for r in resources}
    expected = {
        "nspd://layers",
        "nspd://health",
    }
    assert expected.issubset(resource_uris), f"Missing resources: {expected - resource_uris}"
    # nspd://feature/{cn} is a template
    templates = await server.list_resource_templates()
    template_uris = {t.uri_template for t in templates}
    assert any("feature" in uri for uri in template_uris), (
        "nspd://feature/{cn} resource template not found"
    )


async def test_server_has_prompts():
    """Verify all expected prompts are registered."""
    prompts = await server.list_prompts()
    prompt_names = {p.name for p in prompts}
    expected = {"analyze_land_plot", "compare_properties"}
    assert expected.issubset(prompt_names), f"Missing prompts: {expected - prompt_names}"


# ── Input Validation Tests ────────────────────────────────────────────────


async def _call_tool_with_ctx(tool_name: str, arguments: dict, mock_ctx):
    """Call a tool handler with a mocked context via fn()."""
    from nspd_mcp.infrastructure.helpers import set_test_context

    set_test_context(mock_ctx)
    try:
        tool = await server.get_tool(tool_name)
        assert tool is not None, f"Tool '{tool_name}' not found"
        # FastMCP v3 stores the handler function in .fn
        result = await tool.fn(**arguments)
        return result
    finally:
        set_test_context(None)


# ---- search_objects validation ----


@pytest.mark.parametrize(
    "args,expected_error",
    [
        ({"query": ""}, "Empty query"),
        ({"query": "   "}, "Empty query"),
        ({"query": "notacadastral"}, None),  # Should work as text search
        ({"query": "77:01:0001001:1"}, None),  # Valid cadastral
    ],
)
async def test_search_objects_validation(args, expected_error, mock_context):
    """Test search_objects input validation."""
    mock_context.client.search = AsyncMock(return_value=[])
    result = await _call_tool_with_ctx("search_objects", args, mock_context)
    data = json.loads(result)
    if expected_error:
        assert data.get("error") or "items" not in data, (
            f"Expected error for args={args}, got {data}"
        )
    else:
        assert "items" in data, f"Expected items in result, got {data}"


# ---- get_feature_by_cn validation ----


@pytest.mark.parametrize(
    "cn,should_error",
    [
        ("invalid", True),
        ("12:34", True),
        ("", True),
        ("77:01:0001001:1", False),  # Valid format
        ("50:50:0000000:123456", False),  # Valid format
    ],
)
async def test_get_feature_by_cn_validation(cn, should_error, mock_context):
    """Test cadastral number validation."""
    mock_context.client.find = AsyncMock(return_value=None)
    result = await _call_tool_with_ctx("get_feature_by_cn", {"cadastral_number": cn}, mock_context)
    data = json.loads(result)
    if should_error:
        assert data.get("error") or data.get("found") is False, (
            f"Expected error for cn='{cn}', got {data}"
        )
    else:
        assert "found" in data, f"Expected found field, got {data}"


# ---- search_at_coordinates validation ----


async def _empty_async_gen(*args, **kwargs):
    """Empty async generator that yields nothing (accepts any args)."""
    return
    yield  # pragma: no cover — makes function an async generator


@pytest.mark.parametrize(
    "args,should_error",
    [
        ({"latitude": 55.75, "longitude": 37.62}, False),  # Moscow center
        ({"latitude": 100, "longitude": 37.62}, True),  # Invalid lat
        ({"latitude": 55.75, "longitude": 200}, True),  # Invalid lng
        ({"latitude": -100, "longitude": 0}, True),  # Invalid lat
    ],
)
async def test_coordinate_validation(args, should_error, mock_context):
    """Test coordinate validation."""
    mock_context.client.search_at_coords = AsyncMock(return_value=[])
    mock_context.client.search_in_contour = AsyncMock(return_value=[])
    result = await _call_tool_with_ctx("search_at_coordinates", args, mock_context)
    data = json.loads(result)
    if should_error:
        assert data.get("error") or data.get("total_found") == 0
    else:
        assert "items" in data


# ---- search_in_polygon validation ----


@pytest.mark.parametrize(
    "polygon,should_error",
    [
        ({"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}, False),
        ({"type": "Point", "coordinates": [0, 0]}, True),  # Wrong type
        ({"type": "Polygon"}, True),  # Missing coordinates
        ({"invalid": True}, True),  # Invalid GeoJSON
    ],
)
async def test_polygon_validation(polygon, should_error, mock_context):
    """Test polygon GeoJSON validation."""
    mock_context.client.search_in_contour = AsyncMock(return_value=[])
    mock_context.client.search_in_contour_iter = _empty_async_gen

    result = await _call_tool_with_ctx(
        "search_in_polygon",
        {"geojson_polygon": polygon},
        mock_context,
    )
    data = json.loads(result)
    if should_error:
        assert data.get("error") or data.get("total_found") == 0
    else:
        assert "items" in data


# ── get_server_metrics test ───────────────────────────────────────────────


async def test_get_server_metrics(mock_context):
    """Test server metrics returns expected structure."""
    result = await _call_tool_with_ctx("get_server_metrics", {}, mock_context)
    data = json.loads(result)
    assert "server" in data
    assert "iterative_search" in data


# ── Prompt rendering tests ────────────────────────────────────────────────


async def test_analyze_land_plot_prompt():
    """Test analyze_land_plot prompt template rendering."""
    prompt = await server.get_prompt("analyze_land_plot")
    assert prompt is not None
    result = await server.render_prompt(
        "analyze_land_plot",
        arguments={"cadastral_number": "77:01:0001001:1"},
    )
    # PromptResult has .messages or .content
    all_text = ""
    if hasattr(result, "messages"):
        for m in result.messages:
            if hasattr(m, "content") and hasattr(m.content, "text"):
                all_text += m.content.text + " "
    elif hasattr(result, "content"):
        all_text = str(result.content)
    else:
        all_text = str(result)

    assert "77:01:0001001:1" in all_text
    assert "get_feature_by_cn" in all_text
    # Should contain Russian text
    assert len(all_text) > 100


async def test_compare_properties_prompt():
    """Test compare_properties prompt template rendering."""
    prompt = await server.get_prompt("compare_properties")
    assert prompt is not None
    result = await server.render_prompt(
        "compare_properties",
        arguments={"cadastral_numbers": "77:01:0001001:1, 77:01:0001002:3"},
    )
    all_text = ""
    if hasattr(result, "messages"):
        for m in result.messages:
            if hasattr(m, "content") and hasattr(m.content, "text"):
                all_text += m.content.text + " "
    elif hasattr(result, "content"):
        all_text = str(result.content)
    else:
        all_text = str(result)

    assert "77:01:0001001:1" in all_text
    assert "77:01:0001002:3" in all_text
    assert len(all_text) > 100


# ── Empty results / error path tests ──────────────────────────────────────


async def test_search_objects_empty_result(mock_context):
    """Test empty search result returns proper structure."""
    mock_context.client.search = AsyncMock(return_value=[])
    result = await _call_tool_with_ctx(
        "search_objects",
        {"query": "ZZZZ_NOT_FOUND_ZZZZ", "query_type": "text"},
        mock_context,
    )
    data = json.loads(result)
    assert data["total_found"] == 0
    assert data["items"] == []
    assert data["query"] == "ZZZZ_NOT_FOUND_ZZZZ"


async def test_feature_not_found(mock_context):
    """Test get_feature_by_cn returns found=False for missing features."""
    mock_context.client.find = AsyncMock(return_value=None)
    result = await _call_tool_with_ctx(
        "get_feature_by_cn",
        {"cadastral_number": "77:01:0001001:1"},
        mock_context,
    )
    data = json.loads(result)
    assert data["found"] is False
    assert data["feature"] is None


async def test_server_metrics_basic(mock_context):
    """Test metrics return expected structure."""
    result = await _call_tool_with_ctx("get_server_metrics", {}, mock_context)
    data = json.loads(result)
    assert data["server"]["layers_loaded"] == 5
