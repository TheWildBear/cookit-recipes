"""Diagnostics support for the Cookit Recipes integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import CookitRecipesConfigEntry
from .const import CONF_EXCLUDE_WATER, VERSION


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: CookitRecipesConfigEntry
) -> dict[str, Any]:
    """Return diagnostic data with recipe metadata but without full ingredients."""
    coordinator = entry.runtime_data
    snapshot = coordinator.data
    return {
        "version": VERSION,
        "options": {CONF_EXCLUDE_WATER: entry.options.get(CONF_EXCLUDE_WATER)},
        "recipe_count": len(snapshot.recipes),
        "pending_variants": len(snapshot.pending_variants),
        "last_import": snapshot.last_import,
        "last_detected": snapshot.last_detected.to_dict() if snapshot.last_detected else None,
        "recipes": [
            {
                "source_id": record.source_id,
                "name": record.name,
                "variants": dict(record.variants),
                "ingredient_count": len(record.ingredients),
                "share_code": record.share_code,
                "imported_at": record.imported_at,
                "updated_at": record.updated_at,
            }
            for record in snapshot.recipes.values()
        ],
        "pending_variant_sources": list(snapshot.pending_variants),
    }
