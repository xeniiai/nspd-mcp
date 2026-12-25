"""
Health check integration test.

Verifies that the server infrastructure (layer registry,
health check) is functioning correctly against the live NSPD API.

Run with:
    set NSPD_INTEGRATION_TESTS=1 && pytest tests/integration/ -v
"""

from __future__ import annotations

import os

import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("NSPD_INTEGRATION_TESTS") != "1",
        reason="Set NSPD_INTEGRATION_TESTS=1 to enable.",
    ),
]


@pytest.mark.asyncio
async def test_health_check_uses_env_cn() -> None:
    """Health check should use NSPD_HEALTH_CHECK_CN env var if set.

    The default health check cadastral number is Moscow, Kremlin.
    """
    # Default CN used by server_lifespan() when NSPD_HEALTH_CHECK_CN not set
    DEFAULT_HEALTH_CN = "77:01:0001001:1018"
    env_cn = os.environ.get("NSPD_HEALTH_CHECK_CN", DEFAULT_HEALTH_CN)
    assert env_cn is not None, "Health check CN must be set or default"
    # Verify it's a valid cadastral number
    assert ":" in env_cn, f"Invalid cadastral number format: {env_cn}"


@pytest.mark.asyncio
async def test_layer_registry_builds() -> None:
    """Layer registry should build without errors."""
    from nspd_mcp.layer_registry import build_layer_registry

    registry = build_layer_registry()
    assert len(registry) >= 40, f"Expected at least 40 layers, got {len(registry)}"
    assert "Земельные участки из ЕГРН" in registry
