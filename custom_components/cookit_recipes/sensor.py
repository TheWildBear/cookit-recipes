"""Sensors for the Cookit Recipes integration."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import CookitRecipesConfigEntry
from .const import DOMAIN, NAME, VERSION
from .coordinator import CookitRecipesCoordinator

PARALLEL_UPDATES = 0


class CookitRecipesEntity(CoordinatorEntity[CookitRecipesCoordinator], SensorEntity):
    """Base entity for the recipe library."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: CookitRecipesCoordinator, entry_id: str) -> None:
        super().__init__(coordinator)
        self._entry_id = entry_id

    @property
    def device_info(self) -> DeviceInfo:
        """Group all entities in one service device."""
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name=NAME,
            manufacturer="Community",
            model="Recipe library",
            entry_type=DeviceEntryType.SERVICE,
            sw_version=VERSION,
        )


class CookitRecipesCountSensor(CookitRecipesEntity):
    """Number of recipes in the library."""

    _attr_translation_key = "recipe_count"
    _attr_icon = "mdi:book-open-variant"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: CookitRecipesCoordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id)
        self._attr_unique_id = f"{entry_id}_recipe_count"

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.recipes)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"pending_variants": len(self.coordinator.data.pending_variants)}


class CookitRecipesLastImportSensor(CookitRecipesEntity):
    """Timestamp of the last successful import."""

    _attr_translation_key = "last_import"
    _attr_icon = "mdi:clock-import"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: CookitRecipesCoordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id)
        self._attr_unique_id = f"{entry_id}_last_import"

    @property
    def native_value(self) -> datetime | None:
        value = self.coordinator.data.last_import
        if not value:
            return None
        return dt_util.parse_datetime(value)


class CookitRecipesRecentlyCookedSensor(CookitRecipesEntity):
    """The most recent cooked recipes."""

    _attr_translation_key = "recently_cooked"
    _attr_icon = "mdi:chef-hat"

    def __init__(self, coordinator: CookitRecipesCoordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id)
        self._attr_unique_id = f"{entry_id}_recently_cooked"

    def _recent(self) -> list[Any]:
        cooked = [
            record
            for record in self.coordinator.data.recipes.values()
            if record.last_cooked_at
        ]
        cooked.sort(key=lambda record: record.last_cooked_at, reverse=True)
        return [
            {
                "name": record.name,
                "last_cooked_at": record.last_cooked_at,
                "cook_count": record.cook_count,
            }
            for record in cooked[:5]
        ]

    @property
    def native_value(self) -> str:
        recent = self._recent()
        return str(recent[0]["name"]) if recent else "none"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"recent": self._recent()}


class CookitRecipesLastRecipeSensor(CookitRecipesEntity):
    """The last recipe reported by the appliance."""

    _attr_translation_key = "last_recipe"
    _attr_icon = "mdi:pot-steam"

    def __init__(self, coordinator: CookitRecipesCoordinator, entry_id: str) -> None:
        super().__init__(coordinator, entry_id)
        self._attr_unique_id = f"{entry_id}_last_recipe"

    @property
    def native_value(self) -> str:
        detection = self.coordinator.data.last_detected
        if detection is None:
            return "none"
        return detection.name or "unknown"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        detection = self.coordinator.data.last_detected
        if detection is None:
            return {}
        return {
            "source_id": detection.source_id,
            "variant_id": detection.variant_id,
            "appliance": detection.appliance,
            "detected_at": detection.detected_at,
        }


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CookitRecipesConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the recipe sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            CookitRecipesCountSensor(coordinator, entry.entry_id),
            CookitRecipesLastImportSensor(coordinator, entry.entry_id),
            CookitRecipesLastRecipeSensor(coordinator, entry.entry_id),
            CookitRecipesRecentlyCookedSensor(coordinator, entry.entry_id),
        ]
    )
