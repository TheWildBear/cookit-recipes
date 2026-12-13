"""Tests for events and remaining service paths."""

from __future__ import annotations

import pytest
from custom_components.cookit_recipes.const import (
    DOMAIN,
    EVENT_RECIPE_DETECTED,
    EVENT_RECIPE_IMPORTED,
    SERVICE_IMPORT_RECIPE,
    SERVICE_REMOVE_RECIPE,
    SERVICE_SET_VARIANT,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from tests.helpers import SHARE_URL, SOURCE_ID, VARIANT_ID, make_share_html, setup_entry


async def test_import_event_payload(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    events: list[dict] = []
    remove = hass.bus.async_listen(
        EVENT_RECIPE_IMPORTED, lambda event: events.append(dict(event.data))
    )
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    await hass.async_block_till_done()
    remove()
    assert events
    assert events[0]["source_id"] == SOURCE_ID
    assert events[0]["name"] == "Champignons mit Knoblauchsauce"
    assert events[0]["created"] is True
    assert events[0]["updated"] is False


async def test_detected_event_payloads(hass) -> None:
    await setup_entry(hass)
    events: list[dict] = []
    remove = hass.bus.async_listen(
        EVENT_RECIPE_DETECTED, lambda event: events.append(dict(event.data))
    )
    unknown = await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": "cdd173e2-2d71-4646-9dcc-be4508afb346", "variant_id": "df5a717d"},
        blocking=True,
        return_response=True,
    )
    await hass.async_block_till_done()
    assert unknown["known"] is False
    assert events[-1]["known"] is False
    assert events[-1]["name"] is None

    known = await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": SOURCE_ID, "variant_id": VARIANT_ID},
        blocking=True,
        return_response=True,
    )
    await hass.async_block_till_done()
    assert known["known"] is False
    assert events[-1]["source_id"] == SOURCE_ID
    remove()


async def test_set_variant_second_appliance(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": SOURCE_ID, "variant_id": "variant-a", "appliance": "cookit1"},
        blocking=True,
    )
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": SOURCE_ID, "variant_id": "variant-b", "appliance": "cookit2"},
        blocking=True,
        return_response=True,
    )
    assert result["known"] is True
    recipe = await hass.services.async_call(
        DOMAIN,
        "get_recipe",
        {"source_id": SOURCE_ID},
        blocking=True,
        return_response=True,
    )
    assert recipe["variants"] == {"cookit1": "variant-a", "cookit2": "variant-b"}


async def test_import_parse_error(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html(include_recipe=False))
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_IMPORT_RECIPE,
            {"url": SHARE_URL},
            blocking=True,
        )


async def test_remove_by_source_id(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_REMOVE_RECIPE,
        {"source_id": SOURCE_ID},
        blocking=True,
        return_response=True,
    )
    assert result["source_id"] == SOURCE_ID
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_REMOVE_RECIPE,
            {"source_id": SOURCE_ID},
            blocking=True,
            return_response=True,
        )
