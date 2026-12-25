"""
Integration tests against the live NSPD API.

⚠️  These tests require network access to nspd.gov.ru and may fail
    if the API is unavailable, rate-limited, or has changed.
    They are intended for CI runs (weekly) and manual validation.

Run with:
    set NSPD_INTEGRATION_TESTS=1 && pytest tests/integration/ -v
"""

from __future__ import annotations

import os

import pytest

from nspd_mcp.server import server

# Opt-in via environment variable (not --skipif(True))
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("NSPD_INTEGRATION_TESTS") != "1",
        reason=(
            "Integration tests require live NSPD access. "
            "Set NSPD_INTEGRATION_TESTS=1 to enable."
        ),
    ),
]


@pytest.fixture
def app_context():
    """Get the server's lifespan context for direct client access."""
    ctx = getattr(server, "_lifespan_result", None)
    if ctx is None:
        server_state = getattr(server, "state", None)
        ctx = getattr(server_state, "lifespan_context", None) if server_state else None
    if ctx is None:
        pytest.skip("Server not running — lifespan context unavailable")
    return ctx


@pytest.mark.asyncio
async def test_search_by_known_cadastral():
    """Searching by a known cadastral number should return results."""
    from nspd_mcp.settings import Settings

    settings = Settings()

    # Use the lifespan-created client, or create our own for standalone testing
    ctx = getattr(server, "_lifespan_result", None)
    if ctx is not None:
        client = ctx.client
    else:
        from pathlib import Path

        from hishel import AsyncFileStorage
        from pynspd import AsyncNspd

        storage = AsyncFileStorage(base_path=Path(settings.cache_path), ttl=86400)
        client = AsyncNspd(cache_storage=storage)

    from pynspd import ThemeId

    features = await client.search("77:01:0001001:1018", ThemeId.REAL_ESTATE_OBJECTS)
    assert features is not None, "Expected at least one result"
    assert len(features) > 0
    feat = features[0]
    assert feat.properties is not None
    assert feat.geometry is not None


@pytest.mark.asyncio
async def test_find_known_feature():
    """Finding a known feature by cadastral number should work."""
    client = await _get_client()
    feat = await client.find("77:01:0001001:1018")
    assert feat is not None, "Known cadastral number should be found"
    props = feat.properties.options.model_dump()
    assert len(props) > 0


@pytest.mark.asyncio
async def test_search_not_found():
    """Searching for a nonexistent cadastral number should return None."""
    client = await _get_client()
    from pynspd import ThemeId

    features = await client.search("99:99:9999999:999", ThemeId.REAL_ESTATE_OBJECTS)
    assert features is None


@pytest.mark.asyncio
async def test_layer_registry_has_expected_layers():
    """The layer registry should contain key NSPD layers."""
    from nspd_mcp.layer_registry import build_layer_registry

    registry = build_layer_registry()
    assert "Земельные участки из ЕГРН" in registry
    assert "Здания" in registry
    assert "Кадастровые кварталы" in registry


async def _get_client():
    """Helper to get NSPD client from lifespan or create temporary one."""
    ctx = getattr(server, "_lifespan_result", None)
    if ctx is not None:
        return ctx.client

    from pathlib import Path

    from hishel import AsyncFileStorage
    from pynspd import AsyncNspd

    from nspd_mcp.settings import Settings

    settings = Settings()
    storage = AsyncFileStorage(base_path=Path(settings.cache_path), ttl=86400)
    client = AsyncNspd(cache_storage=storage)
    return client
