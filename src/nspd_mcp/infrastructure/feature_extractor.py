"""Feature extraction helper — eliminates duplication across tool/resource modules.

Provides a single `extract_feature()` function that all tools use to convert
pynspd Feature objects into standardized FeatureResult dicts.
"""

from __future__ import annotations

import logging
from typing import Any

from nspd_mcp.infrastructure.helpers import cached_at
from nspd_mcp.types import FeatureResult

logger = logging.getLogger(__name__)

_CN_KEYS = (
    "cad_num",
    "cad_number",
    "Кадастровый номер",
    "Учетный номер",
)
_ADDRESS_KEYS = (
    "readable_address",
    "address_readable_address",
    "address",
    "Адрес",
)
_AREA_KEYS = (
    "specified_area",
    "land_record_area",
    "build_record_area",
    "params_area",
    "area",
    "declared_area",
    "Площадь уточненная (кв. м)",
    "Площадь общая (кв. м)",
    "Площадь (кв. м)",
    "Площадь",
)


def normalize_feature(feat: Any) -> Any:
    """Cast a generic NSPD feature to its layer-specific model when possible."""
    caster = getattr(feat, "cast", None)
    if caster is None:
        return feat
    try:
        return caster()
    except Exception:
        logger.debug("Could not cast feature to a layer-specific model", exc_info=True)
        return feat


def machine_properties(feat: Any) -> dict[str, Any]:
    """Return machine-readable option properties from a feature."""
    feat = normalize_feature(feat)
    opts = feat.properties.options
    try:
        data = opts.model_dump()
    except (AttributeError, TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def human_properties(feat: Any) -> dict[str, Any]:
    """Return localized option properties, falling back to machine-readable ones."""
    feat = normalize_feature(feat)
    opts = feat.properties.options
    try:
        data = opts.model_dump_human_readable()
    except (AttributeError, TypeError, ValueError):
        data = None
    if isinstance(data, dict) and data:
        return data
    return machine_properties(feat)


def _first_value(props: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for key in keys:
        value = props.get(key)
        if value not in (None, ""):
            return value
    return None


def _as_float(value: Any, cad_num: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        logger.warning("Failed to parse area value: %r (cad_num=%s)", value, cad_num)
        return None


def extract_feature(
    feat: Any,
    human_readable: bool = True,
    include_coordinates: bool = False,
    cadastral_fallback: str = "",
) -> dict:
    """Extract a standard FeatureResult dict from a pynspd feature.

    Args:
        feat: A pynspd NspdFeature instance.
        human_readable: If True, use localized Russian property names.
        include_coordinates: If True, extract geometry coordinates.
        cadastral_fallback: Fallback cadastral number if not found in props.

    Returns:
        FeatureResult.model_dump() dict with standardized feature fields.
    """
    feat = normalize_feature(feat)
    props = feat.properties
    raw_machine = machine_properties(feat)
    raw_human = human_properties(feat)
    raw_props = raw_human if human_readable else raw_machine

    cad_num = (
        _first_value(raw_machine, _CN_KEYS)
        or _first_value(raw_human, _CN_KEYS)
        or cadastral_fallback
    )
    address = _first_value(raw_machine, _ADDRESS_KEYS) or _first_value(raw_human, _ADDRESS_KEYS)
    area = _as_float(
        _first_value(raw_machine, _AREA_KEYS) or _first_value(raw_human, _AREA_KEYS),
        cad_num,
    )

    geom_type = feat.geometry.type if feat.geometry else None
    layer_name = props.category_name

    result = FeatureResult(
        cadastral_number=str(cad_num) if cad_num else "",
        address=str(address) if address else None,
        area=area,
        category=layer_name,
        layer_name=layer_name,
        geometry_type=geom_type,
        additional_props=raw_props,
        cached_at=cached_at(),
    )

    if include_coordinates:
        coordinates = None
        if feat.geometry:
            try:
                coords = feat.geometry.model_dump()
                coordinates = coords.get("coordinates")
            except (AttributeError, TypeError, ValueError) as exc:
                logger.warning("Failed to extract coordinates: %s", exc)
        result.coordinates = coordinates

    return result.model_dump()
