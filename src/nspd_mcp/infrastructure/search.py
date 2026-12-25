"""Shared spatial-search helpers — cross-layer search logic.

Extracted from ``tools/spatial_tools.py`` so that both
``search_at_coordinates`` and ``search_in_polygon`` can use it
without cross-module imports from sibling tool modules.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from nspd_mcp.errors import format_error
from nspd_mcp.layer_registry import resolve_layers

logger = logging.getLogger(__name__)


@dataclass
class LayerSearchResult:
    """Outcome of a multi-layer spatial search."""

    features: list = field(default_factory=list)
    truncated: bool = False
    failed_layers: list[str] = field(default_factory=list)

    @property
    def partial(self) -> bool:
        return self.truncated or bool(self.failed_layers)


def _layer_title(layer_def: object) -> str:
    meta = getattr(layer_def, "layer_meta", None)
    title = getattr(meta, "title", None) if meta is not None else None
    return str(title or layer_def)


def _is_empty_result(exc: Exception) -> bool:
    return format_error(exc) is None


def _resolve_search_layers(
    app: object,
    layer_names: list[str] | None,
    preferred: list[str],
) -> list:
    names = preferred if layer_names is None else layer_names
    resolved = resolve_layers(app.layers, names)
    return list(resolved or [])


def merge_layer_features(buckets: list[list], limit: int) -> tuple[list, bool]:
    """Round-robin merge so the first layer cannot consume the whole limit."""
    merged: list = []
    index = 0
    while len(merged) < limit:
        progressed = False
        for bucket in buckets:
            if index < len(bucket):
                merged.append(bucket[index])
                progressed = True
                if len(merged) >= limit:
                    break
        if not progressed:
            break
        index += 1
    truncated = sum(len(bucket) for bucket in buckets) > len(merged)
    return merged, truncated


async def _collect_layer_features(search_fn, layer_def, limit: int, use_iterative: bool) -> list:
    features: list = []
    if use_iterative:
        async for feat in search_fn(layer_def):
            features.append(feat)
            if len(features) >= limit:
                break
        return features

    feats = await search_fn(layer_def)
    if feats:
        features.extend(feats)
    return features


async def search_across_layers(
    app: object,
    layer_names: list[str] | None,
    preferred: list[str],
    search_fn,
    limit: int,
    use_iterative: bool = False,
) -> LayerSearchResult:
    """Execute a search across multiple NSPD layers with automatic fallback.

    When *layer_names* is provided, only those layers are searched.
    When it's ``None``, the function falls back to *preferred* layers.

    Returns:
        LayerSearchResult with merged features, truncation, and failed layers.
        If every requested layer fails, the last error is raised.
    """
    layer_defs = _resolve_search_layers(app, layer_names, preferred)
    buckets: list[list] = []
    failed_layers: list[str] = []
    last_error: Exception | None = None
    succeeded = 0

    for layer_def in layer_defs:
        title = _layer_title(layer_def)
        try:
            collected = await _collect_layer_features(
                search_fn, layer_def, limit, use_iterative
            )
            buckets.append(collected)
            succeeded += 1
        except Exception as exc:
            if _is_empty_result(exc):
                buckets.append([])
                succeeded += 1
                continue
            last_error = exc
            failed_layers.append(title)
            logger.warning("Layer %s failed: %s", title, exc, exc_info=True)

    if succeeded == 0 and last_error is not None:
        raise last_error

    features, truncated = merge_layer_features(buckets, limit)
    return LayerSearchResult(
        features=features,
        truncated=truncated,
        failed_layers=failed_layers,
    )
