"""Pydantic models for NSPD MCP server responses."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator

CADASTRAL_RE = re.compile(r"^\d{2}:\d{2}:\d{6,7}(?::\d+(?:/\d+)?)?$")
"""Regex for cadastral objects, quarters, and land-plot parts.

Accepted forms:
- object: XX:XX:XXXXXX:XXXX
- quarter: XX:XX:XXXXXXX
- land-plot part: XX:XX:XXXXXX:XXXX/1
"""

# ── English → Russian tab name mapping ────────────────────────────────────

TAB_MAP: dict[str, str] = {
    "land_parts": "Части ЗУ",
    "land_links": "Связанные ЗУ",
    "permission_type": "Виды разрешенного использования",
    "composition_land": "Состав ЕЗП",
    "build_parts": "Части ОКС",
    "objects": "Объекты",
}
"""Maps English tab identifiers to Russian tab titles used by the NSPD API."""

# ── Response models ────────────────────────────────────────────────────────


class FeatureResult(BaseModel):
    """A single feature/object from NSPD, returned by search operations."""

    cadastral_number: str = Field(description="Cadastral number in XX:XX:XXXXXX:XXXX format")
    address: str | None = Field(None, description="Human-readable address")
    area: float | None = Field(None, description="Area in square meters")
    category: str | None = Field(None, description="Land/object category (Russian)")
    layer_name: str = Field(description="NSPD layer name (Russian)")
    geometry_type: str | None = Field(
        None, description="Geometry type: Point, Polygon, MultiPolygon, etc."
    )
    coordinates: list | dict | None = Field(
        None, description="Geographic coordinates of the feature (if available)"
    )
    additional_props: dict[str, Any] = Field(
        default_factory=dict,
        description="Layer-specific properties (cadastral value, status, permitted use, etc.)",
    )
    cached_at: str | None = Field(
        None,
        description="ISO 8601 timestamp when this data was cached. Null = fresh from API.",
    )

    @field_validator("cadastral_number")
    @classmethod
    def _validate_cadastral(cls, v: str) -> str:
        if v and not CADASTRAL_RE.match(v):
            raise ValueError(f"Invalid cadastral number format: {v}")
        return v


class SearchResult(BaseModel):
    """Wrapper for search_objects responses."""

    items: list[FeatureResult] = Field(default_factory=list)
    total_found: int = Field(0, description="Total matching objects found")
    layer_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Count of results per layer, e.g. {'Земельные участки из ЕГРН': 3}",
    )
    query: str = Field(description="Original search query")
    query_type: str = Field(description="Resolved query type: 'cadastral' | 'text'")
    partial: bool = Field(
        False,
        description="True if results were truncated by the limit parameter",
    )
    cached_at: str | None = Field(None, description="ISO 8601 timestamp if results from cache")


class SpatialQuery(BaseModel):
    """Geographic query parameters for spatial searches."""

    latitude: float | None = Field(None, description="WGS84 latitude (-90 to 90)", ge=-90, le=90)
    longitude: float | None = Field(
        None, description="WGS84 longitude (-180 to 180)", ge=-180, le=180
    )
    area_km2_approx: float | None = Field(None, description="Approximate polygon area in km²")


class CoordinateResult(BaseModel):
    """Wrapper for search_at_coordinates responses."""

    items: list[FeatureResult] = Field(default_factory=list)
    total_found: int = Field(0, description="Total objects found at coordinates")
    layer_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Count of results per layer",
    )
    query: SpatialQuery = Field(
        default_factory=SpatialQuery,
        description="The coordinates used for the search",
    )
    partial: bool = Field(
        False,
        description="True if results were truncated by the limit parameter",
    )
    cached_at: str | None = Field(None, description="ISO 8601 timestamp if from cache")


class IterativeLimits(BaseModel):
    """Tracking info for iterative polygon search auto-subdivision."""

    max_features: int = Field(50, description="Maximum features to return before truncation")
    max_levels: int = Field(3, description="Maximum recursion depth (internal)")
    features_returned: int = Field(0, description="Total features yielded across all sub-queries")
    truncated: bool = Field(
        False,
        description="True if search was truncated by feature limit",
    )


class PolygonQueryResult(BaseModel):
    """Wrapper for search_in_polygon responses."""

    items: list[FeatureResult] = Field(default_factory=list)
    total_found: int = Field(0, description="Total objects found in polygon")
    layer_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Count of results per layer",
    )
    query: SpatialQuery = Field(
        default_factory=SpatialQuery,
        description="Query metadata including approximate area",
    )
    partial: bool = Field(
        False,
        description="True if results were truncated by the limit parameter",
    )
    iterative: bool = Field(
        True,
        description="True if iterative (auto-splitting) search was used",
    )
    iterative_limits: IterativeLimits | None = Field(
        None,
        description="Iterative search tracking info (subdivisions, truncation)",
    )
    cached_at: str | None = Field(None, description="ISO 8601 timestamp if from cache")


class TabData(BaseModel):
    """Additional tab data for a feature, returned by get_feature_details."""

    tab_name: str = Field(description="English tab identifier, e.g. 'land_parts'")
    tab_title: str = Field(description="Russian tab title, e.g. 'Части ЗУ'")
    cadastral_number: str = Field(description="Feature these details belong to")
    data: list[dict[str, Any]] | dict[str, Any] | None = Field(
        default=None,
        description="Tab-specific data structure (varies by tab type)",
    )
    total_count: int = Field(0, description="Number of data entries")
    cached_at: str | None = Field(None, description="ISO 8601 timestamp if from cache")


class FeatureQuickResult(BaseModel):
    """Quick feature lookup result from get_feature_by_cn."""

    found: bool = Field(description="Whether the feature was found")
    cadastral_number: str
    feature: FeatureResult | None = Field(None, description="Feature details if found")
    raw_properties: dict[str, Any] | None = Field(
        None,
        description="Complete raw properties from NSPD (machine-readable)",
    )
    raw_human_readable: dict[str, Any] | None = Field(
        None,
        description="Complete localized properties (human-readable Russian names)",
    )
    cached_at: str | None = Field(None, description="ISO 8601 timestamp if from cache")


# ── Server metrics models ───────────────────────────────────────


class ServerMetrics(BaseModel):
    """Complete server operational metrics."""

    server: dict[str, Any] = Field(
        description="Server metadata: startup_time, settings, layers_loaded"
    )
    iterative_search: dict[str, Any] = Field(
        default_factory=lambda: {
            "max_iterations": 50,
            "max_levels": 3,
        },
        description="Iterative search configuration limits",
    )


class HealthStatus(BaseModel):
    """Server health status for nspd://health resource."""

    status: str = Field(description="Overall health: 'healthy' or 'degraded'")
    version: str = Field(description="Server version")
    startup_time: str = Field(description="ISO 8601 startup timestamp")
    layers_loaded: int = Field(0, description="Number of layers registered")
