"""Coordinator for the Cookit Recipes integration."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .models import CookitRecipesSnapshot, Detection, RecipeRecord
from .store import RecipeStore

_LOGGER = logging.getLogger(__name__)


class CookitRecipesCoordinator(DataUpdateCoordinator[CookitRecipesSnapshot]):
    """Own the recipe store and notify entities after changes."""

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=None)
        self.store = RecipeStore(hass)

    async def _async_update_data(self) -> CookitRecipesSnapshot:
        return self.store.snapshot()

    async def async_load(self) -> None:
        """Load the store before the first refresh."""
        await self.store.async_load()

    async def async_save(self) -> None:
        """Persist and notify listeners."""
        await self.store.async_save()
        self.async_set_updated_data(self.store.snapshot())

    async def async_import_recipe(self, record: RecipeRecord) -> tuple[bool, bool]:
        """Import one recipe."""
        created, updated = self.store.upsert(record)
        await self.async_save()
        return created, updated

    async def async_remove_recipe(self, source_id: str) -> RecipeRecord | None:
        """Remove one recipe."""
        removed = self.store.remove(source_id)
        if removed is not None:
            await self.async_save()
        return removed

    async def async_set_variant(
        self, source_id: str, variant_id: str, appliance: str
    ) -> tuple[bool, str | None]:
        """Attach a variant and remember the detection."""
        known, name = self.store.set_variant(source_id, variant_id, appliance)
        detection = Detection(
            source_id=source_id,
            variant_id=variant_id,
            appliance=appliance,
            name=name if known else None,
            detected_at=dt_util.utcnow().isoformat(),
        )
        self.store.set_detection(detection)
        await self.async_save()
        return known, name

    async def async_import_records(self, records: Iterable[RecipeRecord]) -> tuple[int, int]:
        """Merge several complete records."""
        created, updated = self.store.import_records(records)
        if created or updated:
            await self.async_save()
        return created, updated

    async def async_import_export(self, data: Mapping[str, Any]) -> tuple[int, int]:
        """Restore an export object."""
        created, updated = self.store.import_export(data)
        await self.async_save()
        return created, updated

    async def async_import_legacy(self, data: Mapping[str, Any]) -> tuple[int, int]:
        """Merge a legacy recipe book."""
        created, updated = self.store.import_legacy(data)
        if created or updated:
            await self.async_save()
        return created, updated

    def export(self) -> dict[str, Any]:
        """Export the store without touching persistence."""
        return self.store.export()
