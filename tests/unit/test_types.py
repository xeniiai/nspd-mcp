"""Tests for Pydantic models in types.py."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from nspd_mcp.types import (
    CADASTRAL_RE,
    TAB_MAP,
    CoordinateResult,
    FeatureQuickResult,
    FeatureResult,
    HealthStatus,
    IterativeLimits,
    PolygonQueryResult,
    SearchResult,
    ServerMetrics,
    SpatialQuery,
    TabData,
)


class TestCadastralRegex:
    """CADASTRAL_RE should match valid cadastral numbers."""

    @pytest.mark.parametrize(
        "cn",
        [
            "77:01:0001001:1",
            "77:05:0001005:19",
            "50:20:0010203:456",
            "78:34:1234567:89",
            "99:99:9999999:999",
            "77:01:0001001",
            "77:01:0001001:1018/1",
        ],
    )
    def test_valid_cadastral_numbers(self, cn: str) -> None:
        assert CADASTRAL_RE.match(cn), f"Should match: {cn}"

    @pytest.mark.parametrize(
        "cn",
        [
            "",
            "abc",
            "77:01:0001001:1:extra",
            "not-a-cadastral-number",
            "77:01:0001001:abc",
        ],
    )
    def test_invalid_cadastral_numbers(self, cn: str) -> None:
        assert not CADASTRAL_RE.match(cn), f"Should NOT match: {cn}"


class TestFeatureResult:
    """FeatureResult model validation."""

    def test_minimal_valid(self) -> None:
        result = FeatureResult(
            cadastral_number="77:01:0001001:1",
            layer_name="Земельные участки из ЕГРН",
        )
        assert result.cadastral_number == "77:01:0001001:1"
        assert result.layer_name == "Земельные участки из ЕГРН"

    def test_invalid_cadastral(self) -> None:
        with pytest.raises(ValidationError):
            FeatureResult(cadastral_number="invalid", layer_name="Test")

    def test_full_feature(self) -> None:
        result = FeatureResult(
            cadastral_number="77:05:0001005:19",
            address="г Москва, ул Серпуховская Б., вл 58",
            area=1500.5,
            category="Земли населённых пунктов",
            layer_name="Земельные участки из ЕГРН",
            geometry_type="Polygon",
            coordinates=[[[37.6, 55.7], [37.7, 55.8]]],
            additional_props={"cad_cost": "1000000", "status": "active"},
        )
        assert result.area == 1500.5
        assert result.geometry_type == "Polygon"
        assert result.coordinates is not None

    def test_cached_at_default(self) -> None:
        result = FeatureResult(cadastral_number="77:01:0001001:1", layer_name="Test")
        assert result.cached_at is None


class TestSearchResult:
    """SearchResult model validation."""

    def test_empty_search(self) -> None:
        result = SearchResult(
            items=[],
            total_found=0,
            query="77:01:0001001:1",
            query_type="cadastral",
            partial=False,
            layer_counts={},
        )
        assert len(result.items) == 0
        assert result.total_found == 0
        data = result.model_dump()
        assert data["query"] == "77:01:0001001:1"

    def test_with_features(self) -> None:
        feat = FeatureResult(
            cadastral_number="77:01:0001001:1",
            layer_name="Земельные участки из ЕГРН",
        )
        result = SearchResult(
            items=[feat],
            total_found=1,
            layer_counts={"Земельные участки из ЕГРН": 1},
            query="77:01:0001001:1",
            query_type="cadastral",
            partial=False,
        )
        assert result.total_found == 1

    def test_partial_flag(self) -> None:
        result = SearchResult(
            items=[],
            total_found=100,
            query="test",
            query_type="text",
            partial=True,
        )
        assert result.partial is True


class TestTabData:
    """TabData model validation."""

    def test_minimal_tab(self) -> None:
        data = TabData(
            tab_name="land_parts",
            tab_title="Части ЗУ",
            cadastral_number="77:01:0001001:1",
        )
        assert data.tab_name == "land_parts"

    def test_list_data(self) -> None:
        data = TabData(
            tab_name="land_parts",
            tab_title="Части ЗУ",
            cadastral_number="77:01:0001001:1",
            data=[{"part_number": "1", "area": "500"}],
            total_count=1,
        )
        assert data.total_count == 1


class TestFeatureQuickResult:
    """FeatureQuickResult model validation."""

    def test_not_found(self) -> None:
        result = FeatureQuickResult(found=False, cadastral_number="77:01:0001001:999")
        assert result.found is False

    def test_found(self) -> None:
        feat = FeatureResult(cadastral_number="77:01:0001001:1", layer_name="Test")
        result = FeatureQuickResult(
            found=True,
            cadastral_number="77:01:0001001:1",
            feature=feat,
        )
        assert result.found is True


class TestSpatialQuery:
    """SpatialQuery model validation."""

    def test_empty(self) -> None:
        q = SpatialQuery()
        assert q.latitude is None
        assert q.longitude is None

    def test_with_coordinates(self) -> None:
        q = SpatialQuery(latitude=55.7558, longitude=37.6173)
        assert q.latitude == 55.7558
        assert q.longitude == 37.6173

    def test_invalid_latitude(self) -> None:
        with pytest.raises(ValidationError):
            SpatialQuery(latitude=100, longitude=0)

    def test_invalid_longitude(self) -> None:
        with pytest.raises(ValidationError):
            SpatialQuery(latitude=0, longitude=200)

    def test_with_area(self) -> None:
        q = SpatialQuery(area_km2_approx=1.5)
        assert q.area_km2_approx == 1.5


class TestCoordinateResult:
    """CoordinateResult model validation."""

    def test_empty(self) -> None:
        result = CoordinateResult()
        assert result.items == []
        assert result.total_found == 0
        assert result.partial is False

    def test_with_items(self) -> None:
        feat = FeatureResult(cadastral_number="77:01:0001001:1", layer_name="Test")
        result = CoordinateResult(
            items=[feat],
            total_found=1,
            query=SpatialQuery(latitude=55.75, longitude=37.61),
        )
        assert result.total_found == 1
        assert result.query.latitude == 55.75


class TestIterativeLimits:
    """IterativeLimits model validation."""

    def test_defaults(self) -> None:
        limits = IterativeLimits()
        assert limits.max_features == 50
        assert limits.max_levels == 3
        assert limits.features_returned == 0
        assert limits.truncated is False

    def test_custom_values(self) -> None:
        limits = IterativeLimits(
            max_features=100,
            max_levels=5,
            features_returned=23,
            truncated=True,
        )
        assert limits.max_features == 100
        assert limits.features_returned == 23
        assert limits.truncated is True


class TestPolygonQueryResult:
    """PolygonQueryResult model validation."""

    def test_empty(self) -> None:
        result = PolygonQueryResult()
        assert result.iterative is True

    def test_iterative_flag(self) -> None:
        result = PolygonQueryResult(iterative=False)
        assert result.iterative is False

    def test_with_iterative_limits(self) -> None:
        result = PolygonQueryResult(
            query=SpatialQuery(area_km2_approx=0.5),
            iterative=True,
            iterative_limits=IterativeLimits(features_returned=3),
        )
        assert result.query.area_km2_approx == 0.5
        assert result.iterative_limits is not None
        assert result.iterative_limits.features_returned == 3

    def test_with_area(self) -> None:
        result = PolygonQueryResult(
            query=SpatialQuery(area_km2_approx=0.5),
            iterative=True,
        )
        assert result.query.area_km2_approx == 0.5


class TestServerMetrics:
    """ServerMetrics model validation."""

    def test_minimal(self) -> None:
        metrics = ServerMetrics(
            server={"version": "1.0.2"},
        )
        assert metrics.server["version"] == "1.0.2"
        assert metrics.iterative_search["max_iterations"] == 50
        assert metrics.iterative_search["max_levels"] == 3


class TestHealthStatus:
    """HealthStatus model validation."""

    def test_healthy(self) -> None:
        status = HealthStatus(
            status="healthy",
            version="1.0.2",
            startup_time="2026-01-01T00:00:00",
            layers_loaded=60,
        )
        assert status.status == "healthy"
        assert status.layers_loaded == 60


class TestTabMap:
    """TAB_MAP consistency."""

    def test_tab_map_has_expected_keys(self) -> None:
        expected = {
            "land_parts",
            "land_links",
            "permission_type",
            "composition_land",
            "build_parts",
            "objects",
        }
        assert set(TAB_MAP.keys()) == expected

    def test_no_duplicate_values(self) -> None:
        assert len(set(TAB_MAP.values())) == len(TAB_MAP)
