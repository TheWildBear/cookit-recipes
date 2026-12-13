"""Tests for the sensors."""

from __future__ import annotations

from custom_components.cookit_recipes.const import (
    DOMAIN,
    SERVICE_IMPORT_RECIPE,
    SERVICE_SET_VARIANT,
)
from homeassistant.helpers import entity_registry as er

from tests.helpers import SHARE_URL, SOURCE_ID, VARIANT_ID, make_share_html, setup_entry


async def test_sensors_initial(hass) -> None:
    await setup_entry(hass)
    assert hass.states.get("sensor.cookit_recipes_last_detected_recipe").state == "none"
    assert hass.states.get("sensor.cookit_recipes_last_import").state == "unknown"


async def test_count_sensor_is_disabled_by_default(hass) -> None:
    await setup_entry(hass)
    registry = er.async_get(hass)
    entry = registry.async_get("sensor.cookit_recipes_recipe_count")
    assert entry is not None
    assert entry.disabled_by is not None


async def test_last_recipe_sensor(hass, aioclient_mock) -> None:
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
        {"source_id": SOURCE_ID, "variant_id": VARIANT_ID},
        blocking=True,
    )
    state = hass.states.get("sensor.cookit_recipes_last_detected_recipe")
    assert state.state == "Champignons mit Knoblauchsauce"
    assert state.attributes["source_id"] == SOURCE_ID
    assert state.attributes["variant_id"] == VARIANT_ID
    assert state.attributes["appliance"] == "cookit"
    assert hass.states.get("sensor.cookit_recipes_last_import").state != "unknown"


async def test_last_recipe_sensor_unknown(hass) -> None:
    await setup_entry(hass)
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": "cdd173e2-2d71-4646-9dcc-be4508afb346", "variant_id": "df5a717d"},
        blocking=True,
    )
    assert hass.states.get("sensor.cookit_recipes_last_detected_recipe").state == "unknown"
