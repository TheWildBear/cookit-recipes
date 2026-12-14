"""Coordinator for the Cookit Recipes integration."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_APPLIANCE,
    CONF_CAPTURE_DELAY,
    CONF_CAPTURE_ENABLED,
    CONF_NOTIFY_ON_UNKNOWN,
    CONF_SOURCE_ENTITY,
    CONF_VARIANT_ENTITY,
    DEFAULT_APPLIANCE,
    DEFAULT_CAPTURE_DELAY,
    DEFAULT_CAPTURE_ENABLED,
    DEFAULT_NOTIFY_ON_UNKNOWN,
    DOMAIN,
)
from .models import CookitRecipesSnapshot, Detection, RecipeRecord
from .notifications import async_notify_unknown
from .store import RecipeStore

_LOGGER = logging.getLogger(__name__)


class CookitRecipesCoordinator(DataUpdateCoordinator[CookitRecipesSnapshot]):
    """Own the recipe store and notify entities after changes."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry[Any] | None = None
    ) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=None)
        self.store = RecipeStore(hass)
        self.options: dict[str, Any] = dict(entry.options) if entry else {}
        self._capture_unsub: Any = None
        self._capture_timer: Any = None

    @callback
    def async_start_capture(self) -> None:
        """Start automatic variant capture when configured."""
        self.async_stop_capture()
        if not self.options.get(CONF_CAPTURE_ENABLED, DEFAULT_CAPTURE_ENABLED):
            return
        source = self.options.get(CONF_SOURCE_ENTITY)
        variant = self.options.get(CONF_VARIANT_ENTITY)
        if not isinstance(source, str) or not isinstance(variant, str):
            return
        self._capture_unsub = async_track_state_change_event(
            self.hass, [source], self._handle_capture_event
        )

    @callback
    def _handle_capture_event(self, event: Event[EventStateChangedData]) -> None:
        new_state = event.data.get("new_state")
        if new_state is None or new_state.state in ("unknown", "unavailable", "", "none"):
            return
        if self._capture_timer is not None:
            self._capture_timer()
        delay = self.options.get(CONF_CAPTURE_DELAY, DEFAULT_CAPTURE_DELAY)
        try:
            seconds = max(3, min(60, int(delay)))
        except (TypeError, ValueError):
            seconds = DEFAULT_CAPTURE_DELAY
        self._capture_timer = async_call_later(self.hass, seconds, self._async_capture)

    async def _async_capture(self, _now: Any) -> None:
        self._capture_timer = None
        source = self.options.get(CONF_SOURCE_ENTITY)
        variant = self.options.get(CONF_VARIANT_ENTITY)
        if not isinstance(source, str) or not isinstance(variant, str):
            return
        source_state = self.hass.states.get(source)
        variant_state = self.hass.states.get(variant)
        if (
            source_state is None
            or variant_state is None
            or source_state.state in ("unknown", "unavailable", "", "none")
            or variant_state.state in ("unknown", "unavailable", "")
        ):
            return
        appliance = str(self.options.get(CONF_APPLIANCE, DEFAULT_APPLIANCE))
        known, _name = await self.async_set_variant(
            source_state.state, variant_state.state, appliance
        )
        if known:
            self.store.mark_cooked(source_state.state)
            await self.async_save()
        elif (  # noqa: SIM102
            self.options.get(CONF_NOTIFY_ON_UNKNOWN, DEFAULT_NOTIFY_ON_UNKNOWN)
            and self.store.should_notify_unknown(source_state.state)
        ):
            if await async_notify_unknown(
                self.hass,
                self.options,
                source_state.state,
                variant_state.state,
            ):
                self.store.mark_unknown_notified(source_state.state)
                await self.async_save()

    @callback
    def async_stop_capture(self) -> None:
        """Stop automatic capture and cancel pending timers."""
        if self._capture_unsub is not None:
            self._capture_unsub()
            self._capture_unsub = None
        if self._capture_timer is not None:
            self._capture_timer()
            self._capture_timer = None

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
