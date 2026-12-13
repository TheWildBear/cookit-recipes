"""Notification helpers for the Cookit Recipes integration."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceNotFound

from .const import (
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_ON_IMPORT,
    CONF_NOTIFY_ON_UNKNOWN,
    CONF_NOTIFY_TARGETS,
    DEFAULT_NOTIFY_ENABLED,
    DEFAULT_NOTIFY_ON_IMPORT,
    DEFAULT_NOTIFY_ON_UNKNOWN,
)
from .models import RecipeRecord

_LOGGER = logging.getLogger(__name__)


async def async_notify_import(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    record: RecipeRecord,
    *,
    created: bool,
) -> bool:
    """Send a normal notification after a successful service import."""
    if not options.get(CONF_NOTIFY_ENABLED, DEFAULT_NOTIFY_ENABLED):
        return False
    if not options.get(CONF_NOTIFY_ON_IMPORT, DEFAULT_NOTIFY_ON_IMPORT):
        return False
    action = "importiert" if created else "aktualisiert"
    return await _async_notify(
        hass,
        options,
        "Cookit-Rezept importiert",
        f"{record.name} wurde {action}.",
    )


async def async_notify_unknown(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    source_id: str,
    variant_id: str,
) -> bool:
    """Send a normal notification for an unknown recipe detection."""
    if not options.get(CONF_NOTIFY_ENABLED, DEFAULT_NOTIFY_ENABLED):
        return False
    if not options.get(CONF_NOTIFY_ON_UNKNOWN, DEFAULT_NOTIFY_ON_UNKNOWN):
        return False
    return await _async_notify(
        hass,
        options,
        "Neues Cookit-Rezept erkannt",
        (
            f"Quelle: {source_id}\nVariante: {variant_id}\n\n"
            "Das Rezept ist noch nicht in cookit_recipes. "
            "In der Home-Connect-App teilen und den Link mit "
            "cookit_recipes.import_recipe importieren."
        ),
    )


async def async_notify_missing_variant(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    record: RecipeRecord,
) -> bool:
    """Send one actionable notification for a recipe without a variant."""
    return await _async_notify(
        hass,
        options,
        f"{record.name}: Variante fehlt",
        (
            "Der Cookit braucht ContentSourceId UND ContentVariantId. "
            "Tippen öffnet das Rezept in der Home-Connect-App; von dort an den "
            "Cookit senden. Die automatische Erfassung speichert die Variante."
        ),
        extra_data={
            "clickAction": record.app_link,
            "notification_icon": "mdi:link-variant",
            "tag": f"cookit-variante-{record.source_id}",
        },
    )


async def _async_notify(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    title: str,
    message: str,
    *,
    extra_data: Mapping[str, Any] | None = None,
) -> bool:
    targets = options.get(CONF_NOTIFY_TARGETS) or []
    if not isinstance(targets, (list, tuple)):
        return False
    sent = False
    for target in targets:
        if not isinstance(target, str) or "." not in target:
            continue
        domain, service = target.split(".", 1)
        data: dict[str, Any] = {"title": title, "message": message}
        if extra_data:
            data.update(extra_data)
        try:
            await hass.services.async_call(
                domain,
                service,
                data,
                blocking=False,
            )
            sent = True
        except (HomeAssistantError, ServiceNotFound) as err:
            _LOGGER.warning("Notification target %s failed: %s", target, err)
    return sent
