"""Tests for multi-layer spatial search helpers."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from nspd_mcp.infrastructure.search import merge_layer_features, search_across_layers
from nspd_mcp.layer_registry import COORDS_PREFERRED_LAYERS


def test_merge_layer_features_round_robins() -> None:
    merged, truncated = merge_layer_features(
        [["land-1", "land-2", "land-3"], ["bldg-1", "bldg-2"]],
        limit=3,
    )
    assert merged == ["land-1", "bldg-1", "land-2"]
    assert truncated is True


@pytest.mark.asyncio
async def test_search_across_layers_uses_preferred_when_names_missing() -> None:
    land = SimpleNamespace(layer_meta=SimpleNamespace(title="Земельные участки из ЕГРН"))
    buildings = SimpleNamespace(layer_meta=SimpleNamespace(title="Здания"))
    app = MagicMock()
    app.layers = {
        "Земельные участки из ЕГРН": land,
        "Здания": buildings,
        "Кадастровые кварталы": SimpleNamespace(
            layer_meta=SimpleNamespace(title="Кадастровые кварталы")
        ),
        "Сооружения": SimpleNamespace(layer_meta=SimpleNamespace(title="Сооружения")),
        "Объекты незавершенного строительства": SimpleNamespace(
            layer_meta=SimpleNamespace(title="Объекты незавершенного строительства")
        ),
    }

    async def search_fn(layer_def):
        title = layer_def.layer_meta.title
        if title == "Земельные участки из ЕГРН":
            return ["land"]
        if title == "Здания":
            return ["building"]
        return []

    result = await search_across_layers(
        app,
        None,
        COORDS_PREFERRED_LAYERS,
        search_fn=search_fn,
        limit=10,
    )

    assert result.features == ["land", "building"]
    assert result.failed_layers == []


@pytest.mark.asyncio
async def test_search_across_layers_raises_when_every_layer_fails() -> None:
    land = SimpleNamespace(layer_meta=SimpleNamespace(title="Земельные участки из ЕГРН"))
    app = MagicMock()
    app.layers = {"Земельные участки из ЕГРН": land}

    async def search_fn(_layer_def):
        raise RuntimeError("nspd down")

    with pytest.raises(RuntimeError, match="nspd down"):
        await search_across_layers(
            app,
            ["Земельные участки из ЕГРН"],
            COORDS_PREFERRED_LAYERS,
            search_fn=search_fn,
            limit=5,
        )


@pytest.mark.asyncio
async def test_search_across_layers_keeps_partial_failures() -> None:
    land = SimpleNamespace(layer_meta=SimpleNamespace(title="Земельные участки из ЕГРН"))
    buildings = SimpleNamespace(layer_meta=SimpleNamespace(title="Здания"))
    app = MagicMock()
    app.layers = {
        "Земельные участки из ЕГРН": land,
        "Здания": buildings,
    }

    async def search_fn(layer_def):
        if layer_def.layer_meta.title == "Здания":
            raise RuntimeError("buildings timeout")
        return ["land"]

    result = await search_across_layers(
        app,
        ["Земельные участки из ЕГРН", "Здания"],
        COORDS_PREFERRED_LAYERS,
        search_fn=search_fn,
        limit=5,
    )

    assert result.features == ["land"]
    assert result.failed_layers == ["Здания"]
    assert result.partial is True


@pytest.mark.asyncio
async def test_search_at_coordinates_default_layers_are_queried(mock_context=None) -> None:
    """Guard against the previous bug: default coordinate search skipped all layers."""
    from nspd_mcp.infrastructure.helpers import set_test_context
    from nspd_mcp.server import server
    from nspd_mcp.settings import Settings

    ctx = MagicMock()
    ctx.settings = Settings()
    ctx.startup_time = "2026-01-01T00:00:00"
    ctx.layers = {
        title: SimpleNamespace(layer_meta=SimpleNamespace(title=title))
        for title in COORDS_PREFERRED_LAYERS
    }
    ctx.client = AsyncMock()
    ctx.client.search_at_coords = AsyncMock(return_value=[])

    set_test_context(ctx)
    try:
        tool = await server.get_tool("search_at_coordinates")
        raw = await tool.fn(latitude=55.75, longitude=37.62)
    finally:
        set_test_context(None)

    assert ctx.client.search_at_coords.await_count == len(COORDS_PREFERRED_LAYERS)
    assert '"total_found": 0' in raw
