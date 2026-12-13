"""Service actions for the Cookit Recipes integration."""

from __future__ import annotations

import logging
from typing import Any, cast

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.issue_registry import async_delete_issue
from homeassistant.util import dt as dt_util

from .api import InvalidRecipeUrl, RecipeError, async_fetch_recipe
from .const import (
    CONF_APPLIANCE,
    CONF_EXCLUDE_INGREDIENTS,
    CONF_EXCLUDE_WATER,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_TARGETS,
    DEFAULT_APPLIANCE,
    DEFAULT_EXCLUDE_INGREDIENTS,
    DEFAULT_EXCLUDE_WATER,
    DOMAIN,
    EVENT_RECIPE_DETECTED,
    EVENT_RECIPE_IMPORTED,
    ISSUE_INITIAL_IMPORT,
    MISSING_VARIANT_LIMIT,
    SERVICE_EXPORT_DATA,
    SERVICE_GET_RECIPE,
    SERVICE_GET_SHOPPING_LIST,
    SERVICE_IMPORT_DATA,
    SERVICE_IMPORT_RECIPE,
    SERVICE_LIST_RECIPES,
    SERVICE_NOTIFY_MISSING_VARIANTS,
    SERVICE_REFRESH_ALL,
    SERVICE_REFRESH_RECIPE,
    SERVICE_REMOVE_RECIPE,
    SERVICE_SET_VARIANT,
    WATER_PATTERN,
)
from .coordinator import CookitRecipesCoordinator
from .models import RecipeRecord
from .notifications import async_notify_import, async_notify_missing_variant

_LOGGER = logging.getLogger(__name__)

SCHEMA_IMPORT_RECIPE = vol.Schema(
    {
        vol.Required("url"): cv.string,
    }
)
SCHEMA_GET_RECIPE = vol.Schema(
    {
        vol.Optional("name"): cv.string,
        vol.Optional("source_id"): cv.string,
    }
)
SCHEMA_LIST_RECIPES = vol.Schema(
    {
        vol.Optional("query", default=""): cv.string,
    }
)
SCHEMA_SET_VARIANT = vol.Schema(
    {
        vol.Required("source_id"): cv.string,
        vol.Required("variant_id"): cv.string,
        vol.Optional("appliance"): cv.string,
    }
)
SCHEMA_GET_SHOPPING_LIST = vol.Schema(
    {
        vol.Required("recipes"): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional("exclude_water"): cv.boolean,
    }
)
SCHEMA_REMOVE_RECIPE = vol.Schema(
    {
        vol.Optional("name"): cv.string,
        vol.Optional("source_id"): cv.string,
    }
)
SCHEMA_IMPORT_DATA = vol.Schema(
    {
        vol.Required("data"): vol.Any(dict, list),
    }
)
SCHEMA_REFRESH_RECIPE = vol.Schema(
    {
        vol.Optional("name"): cv.string,
        vol.Optional("source_id"): cv.string,
    }
)


def get_entry_and_coordinator(
    hass: HomeAssistant,
) -> tuple[Any, CookitRecipesCoordinator]:
    """Return the loaded config entry and its coordinator."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED and isinstance(
            entry.runtime_data, CookitRecipesCoordinator
        ):
            return entry, entry.runtime_data
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="not_loaded",
    )


def _not_found(name: str | None, source_id: str | None) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="unknown_recipe",
        translation_placeholders={"recipe": name or source_id or ""},
    )


async def _async_import_recipe(call: ServiceCall) -> ServiceResponse:
    hass = call.hass
    entry, coordinator = get_entry_and_coordinator(hass)
    url = cast(str, call.data["url"]).strip()
    try:
        record = await async_fetch_recipe(async_get_clientsession(hass), url)
    except InvalidRecipeUrl as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_url",
            translation_placeholders={"url": url},
        ) from err
    except RecipeError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="cannot_fetch",
            translation_placeholders={"url": url},
        ) from err

    created, updated = await coordinator.async_import_recipe(record)
    await async_notify_import(hass, entry.options, record, created=created)
    async_delete_issue(hass, DOMAIN, f"{ISSUE_INITIAL_IMPORT}_{entry.entry_id}")
    hass.bus.async_fire(
        EVENT_RECIPE_IMPORTED,
        {
            "source_id": record.source_id,
            "name": record.name,
            "created": created,
            "updated": updated,
        },
    )
    return {
        "source_id": record.source_id,
        "name": record.name,
        "created": created,
        "updated": updated,
        "servings": record.servings,
        "ingredients": len(record.ingredients),
    }


async def _async_get_recipe(call: ServiceCall) -> ServiceResponse:
    _entry, coordinator = get_entry_and_coordinator(call.hass)
    name = cast(str | None, call.data.get("name"))
    source_id = cast(str | None, call.data.get("source_id"))
    if bool(name) == bool(source_id):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="exactly_one_selector",
        )
    record = coordinator.store.resolve(name=name, source_id=source_id)
    if record is None:
        raise _not_found(name, source_id)
    return record.to_dict()


async def _async_list_recipes(call: ServiceCall) -> ServiceResponse:
    _entry, coordinator = get_entry_and_coordinator(call.hass)
    query = cast(str, call.data.get("query", "")).strip().casefold()
    records = sorted(coordinator.store.recipes.values(), key=lambda item: item.name.casefold())
    if query:
        records = [
            record
            for record in records
            if query in record.name.casefold() or query in record.source_id.casefold()
        ]
    return {
        "count": len(records),
        "recipes": [
            {
                "source_id": record.source_id,
                "name": record.name,
                "variants": dict(record.variants),
            }
            for record in records
        ],
    }


async def _async_set_variant(call: ServiceCall) -> ServiceResponse:
    hass = call.hass
    entry, coordinator = get_entry_and_coordinator(hass)
    source_id = cast(str, call.data["source_id"])
    variant_id = cast(str, call.data["variant_id"])
    appliance = cast(str | None, call.data.get(CONF_APPLIANCE))
    if not appliance:
        appliance = cast(
            str, entry.options.get(CONF_APPLIANCE, DEFAULT_APPLIANCE)
        )
    known, name = await coordinator.async_set_variant(source_id, variant_id, appliance)
    hass.bus.async_fire(
        EVENT_RECIPE_DETECTED,
        {
            "source_id": source_id,
            "variant_id": variant_id,
            "appliance": appliance,
            "name": name,
            "known": known,
        },
    )
    return {
        "known": known,
        "name": name,
        "source_id": source_id,
        "variant_id": variant_id,
        "appliance": appliance,
    }


async def _async_get_shopping_list(call: ServiceCall) -> ServiceResponse:
    entry, coordinator = get_entry_and_coordinator(call.hass)
    requested = cast(list[str], call.data["recipes"])
    exclude_water = cast(bool | None, call.data.get(CONF_EXCLUDE_WATER))
    if exclude_water is None:
        exclude_water = bool(entry.options.get(CONF_EXCLUDE_WATER, DEFAULT_EXCLUDE_WATER))
    terms_raw = entry.options.get(CONF_EXCLUDE_INGREDIENTS, DEFAULT_EXCLUDE_INGREDIENTS)
    terms = [
        str(term).strip().casefold()
        for term in terms_raw
        if isinstance(term, str) and str(term).strip()
    ] if isinstance(terms_raw, (list, tuple)) else []

    ingredients: list[str] = []
    seen: set[str] = set()
    excluded: list[str] = []
    missing: list[str] = []
    resolved: list[str] = []

    for name in requested:
        record = coordinator.store.resolve(name=name)
        if record is None:
            missing.append(name)
            continue
        if record.name in resolved:
            continue
        resolved.append(record.name)
        for ingredient in record.ingredients:
            if exclude_water and WATER_PATTERN.match(ingredient):
                excluded.append(ingredient)
                continue
            if any(term in ingredient.casefold() for term in terms):
                excluded.append(ingredient)
                continue
            key = ingredient.casefold()
            if key in seen:
                continue
            seen.add(key)
            ingredients.append(ingredient)

    return cast(
        ServiceResponse,
        {
            "recipes": resolved,
            "missing": missing,
            "ingredients": ingredients,
            "excluded": excluded,
        },
    )


async def async_notify_missing_variants_batch(
    hass: HomeAssistant, entry: Any, coordinator: CookitRecipesCoordinator
) -> dict[str, Any]:
    """Send up to ten reminders or one persistent summary."""
    options = entry.options
    appliance = str(options.get(CONF_APPLIANCE, DEFAULT_APPLIANCE))
    missing = [
        record
        for record in coordinator.store.recipes.values()
        if not record.variants.get(appliance)
    ]
    missing.sort(key=lambda record: (record.variant_reminder_at or "", record.name.casefold()))
    if not missing:
        return {
            "sent": 0,
            "missing_total": 0,
            "reminded_total": 0,
            "persistent": False,
        }

    unreminded = [record for record in missing if not record.variant_reminder_at]
    batch = unreminded[:MISSING_VARIANT_LIMIT]
    if not batch:
        batch = missing[:MISSING_VARIANT_LIMIT]

    if options.get(CONF_NOTIFY_ENABLED, False) and options.get(CONF_NOTIFY_TARGETS):
        sent = 0
        now = dt_util.utcnow().isoformat()
        for record in batch:
            if await async_notify_missing_variant(hass, options, record):
                record.variant_reminder_at = now
                sent += 1
        if sent:
            await coordinator.async_save()
            return {
                "sent": sent,
                "missing_total": len(missing),
                "reminded_total": sum(
                    1 for record in missing if record.variant_reminder_at
                ),
                "persistent": False,
            }

    names = ", ".join(record.name for record in missing)
    await hass.services.async_call(
        "persistent_notification",
        "create",
        {
            "notification_id": "cookit_missing_variants",
            "title": f"{len(missing)} Rezepte ohne Variante",
            "message": (
                "In der Home-Connect-App öffnen und an den Cookit senden:\n\n"
                f"{names}"
            ),
        },
        blocking=False,
    )
    return {
        "sent": 0,
        "missing_total": len(missing),
        "reminded_total": sum(1 for record in missing if record.variant_reminder_at),
        "persistent": True,
    }


async def _async_notify_missing_variants(call: ServiceCall) -> ServiceResponse:
    entry, coordinator = get_entry_and_coordinator(call.hass)
    return await async_notify_missing_variants_batch(call.hass, entry, coordinator)


async def _async_refresh_recipe(call: ServiceCall) -> ServiceResponse:
    hass = call.hass
    _entry, coordinator = get_entry_and_coordinator(hass)
    name = cast(str | None, call.data.get("name"))
    source_id = cast(str | None, call.data.get("source_id"))
    if bool(name) == bool(source_id):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="exactly_one_selector",
        )
    record = coordinator.store.resolve(name=name, source_id=source_id)
    if record is None:
        raise _not_found(name, source_id)
    if not record.share_url:
        return {"updated": False, "skipped": True, "name": record.name}
    try:
        fresh = await async_fetch_recipe(async_get_clientsession(hass), record.share_url)
    except InvalidRecipeUrl as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_url",
            translation_placeholders={"url": record.share_url},
        ) from err
    except RecipeError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="cannot_fetch",
            translation_placeholders={"url": record.share_url},
        ) from err
    await coordinator.async_import_recipe(fresh)
    return {"updated": True, "skipped": False, "name": fresh.name, "source_id": fresh.source_id}


async def _async_refresh_all(call: ServiceCall) -> ServiceResponse:
    hass = call.hass
    _entry, coordinator = get_entry_and_coordinator(hass)
    updated = skipped = 0
    errors: list[str] = []
    for record in list(coordinator.store.recipes.values()):
        if not record.share_url:
            skipped += 1
            continue
        try:
            fresh = await async_fetch_recipe(
                async_get_clientsession(hass), record.share_url
            )
        except RecipeError:
            errors.append(record.name)
            continue
        await coordinator.async_import_recipe(fresh)
        updated += 1
    return cast(
        ServiceResponse,
        {"updated": updated, "skipped": skipped, "errors": errors},
    )


async def _async_remove_recipe(call: ServiceCall) -> ServiceResponse:
    _entry, coordinator = get_entry_and_coordinator(call.hass)
    name = cast(str | None, call.data.get("name"))
    source_id = cast(str | None, call.data.get("source_id"))
    if bool(name) == bool(source_id):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="exactly_one_selector",
        )
    record = coordinator.store.resolve(name=name, source_id=source_id)
    if record is None:
        raise _not_found(name, source_id)
    await coordinator.async_remove_recipe(record.source_id)
    return {"removed": record.name, "source_id": record.source_id}


async def _async_export_data(call: ServiceCall) -> ServiceResponse:
    _entry, coordinator = get_entry_and_coordinator(call.hass)
    return coordinator.export()


async def _async_import_data(call: ServiceCall) -> ServiceResponse:
    _entry, coordinator = get_entry_and_coordinator(call.hass)
    data = call.data["data"]
    if isinstance(data, dict) and isinstance(data.get("rezepte"), dict):
        created, updated = await coordinator.async_import_legacy(data)
    elif isinstance(data, dict) and isinstance(data.get("recipes"), list):
        try:
            created, updated = await coordinator.async_import_export(data)
        except (TypeError, ValueError) as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_data",
            ) from err
    elif isinstance(data, list):
        records: list[RecipeRecord] = []
        try:
            for item in data:
                if not isinstance(item, dict):
                    raise TypeError("record is not an object")
                records.append(RecipeRecord.from_dict(item))
        except (TypeError, ValueError) as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_data",
            ) from err
        created, updated = await coordinator.async_import_records(records)
    else:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_data",
        )
    return {"created": created, "updated": updated}


async def async_register_services(hass: HomeAssistant) -> None:
    """Register all service actions once."""
    services = hass.services
    services.async_register(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        _async_import_recipe,
        schema=SCHEMA_IMPORT_RECIPE,
        supports_response=SupportsResponse.OPTIONAL,
    )
    services.async_register(
        DOMAIN,
        SERVICE_GET_RECIPE,
        _async_get_recipe,
        schema=SCHEMA_GET_RECIPE,
        supports_response=SupportsResponse.ONLY,
    )
    services.async_register(
        DOMAIN,
        SERVICE_LIST_RECIPES,
        _async_list_recipes,
        schema=SCHEMA_LIST_RECIPES,
        supports_response=SupportsResponse.ONLY,
    )
    services.async_register(
        DOMAIN,
        SERVICE_SET_VARIANT,
        _async_set_variant,
        schema=SCHEMA_SET_VARIANT,
        supports_response=SupportsResponse.OPTIONAL,
    )
    services.async_register(
        DOMAIN,
        SERVICE_GET_SHOPPING_LIST,
        _async_get_shopping_list,
        schema=SCHEMA_GET_SHOPPING_LIST,
        supports_response=SupportsResponse.ONLY,
    )
    services.async_register(
        DOMAIN,
        SERVICE_NOTIFY_MISSING_VARIANTS,
        _async_notify_missing_variants,
        supports_response=SupportsResponse.OPTIONAL,
    )
    services.async_register(
        DOMAIN,
        SERVICE_REFRESH_RECIPE,
        _async_refresh_recipe,
        schema=SCHEMA_REFRESH_RECIPE,
        supports_response=SupportsResponse.OPTIONAL,
    )
    services.async_register(
        DOMAIN,
        SERVICE_REFRESH_ALL,
        _async_refresh_all,
        supports_response=SupportsResponse.OPTIONAL,
    )
    services.async_register(
        DOMAIN,
        SERVICE_REMOVE_RECIPE,
        _async_remove_recipe,
        schema=SCHEMA_REMOVE_RECIPE,
        supports_response=SupportsResponse.OPTIONAL,
    )
    services.async_register(
        DOMAIN,
        SERVICE_EXPORT_DATA,
        _async_export_data,
        supports_response=SupportsResponse.ONLY,
    )
    services.async_register(
        DOMAIN,
        SERVICE_IMPORT_DATA,
        _async_import_data,
        schema=SCHEMA_IMPORT_DATA,
        supports_response=SupportsResponse.OPTIONAL,
    )
