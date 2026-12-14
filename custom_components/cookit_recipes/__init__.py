"""Set up the Cookit Recipes integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.issue_registry import (
    IssueSeverity,
    async_create_issue,
    async_delete_issue,
)

from .api import RecipeError, async_fetch_recipe
from .backup import BackupDownloadView
from .const import (
    CONF_INITIAL_IMPORTED,
    CONF_INITIAL_URL,
    DOMAIN,
    ISSUE_INITIAL_IMPORT,
    PLATFORMS,
)
from .coordinator import CookitRecipesCoordinator
from .services import async_register_services
from .store import StoreError

_LOGGER = logging.getLogger(__name__)

CookitRecipesConfigEntry = ConfigEntry[CookitRecipesCoordinator]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Register the integration-wide service actions."""
    await async_register_services(hass)
    hass.http.register_view(BackupDownloadView(hass))
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CookitRecipesConfigEntry) -> bool:
    """Set up a recipe library entry."""
    coordinator = CookitRecipesCoordinator(hass, entry)
    entry.runtime_data = coordinator
    try:
        await coordinator.async_load()
        await coordinator.async_config_entry_first_refresh()
    except StoreError as err:
        raise ConfigEntryNotReady("recipe store could not be read") from err

    if not entry.data.get(CONF_INITIAL_IMPORTED) and (url := entry.data.get(CONF_INITIAL_URL)):
        try:
            record = await async_fetch_recipe(async_get_clientsession(hass), str(url))
        except RecipeError as err:
            _LOGGER.warning("Initial recipe import failed for %s: %s", url, err)
            async_create_issue(
                hass,
                DOMAIN,
                f"{ISSUE_INITIAL_IMPORT}_{entry.entry_id}",
                is_fixable=False,
                severity=IssueSeverity.WARNING,
                translation_key="initial_import_failed",
                translation_placeholders={"url": str(url)},
            )
        else:
            await coordinator.async_import_recipe(record)
            async_delete_issue(hass, DOMAIN, f"{ISSUE_INITIAL_IMPORT}_{entry.entry_id}")
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, CONF_INITIAL_IMPORTED: True}
        )

    coordinator.async_start_capture()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CookitRecipesConfigEntry) -> bool:
    """Unload a recipe library entry."""
    coordinator = getattr(entry, "runtime_data", None)
    if isinstance(coordinator, CookitRecipesCoordinator):
        coordinator.async_stop_capture()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: CookitRecipesConfigEntry) -> None:
    """Clean up repair issues when the entry is removed."""
    async_delete_issue(hass, DOMAIN, f"{ISSUE_INITIAL_IMPORT}_{entry.entry_id}")
