"""Tests for the sensors."""

from __future__ import annotations

from custom_components.cookit_recipes.const import (
    DOMAIN,
    SERVICE_IMPORT_RECIPE,
    SERVICE_SET_VARIANT,
)
from custom_components.cookit_recipes.models import RecipeRecord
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


async def test_recently_cooked_sensor(hass) -> None:
    entry = await setup_entry(hass, entry_id="sensor-recently-cooked")
    assert hass.states.get("sensor.cookit_recipes_recently_cooked").state == "none"
    entry.runtime_data.store.upsert(
        RecipeRecord(
            source_id=SOURCE_ID,
            name="Alpha",
            ingredients=("1 Ei",),
            last_cooked_at="2026-12-13T10:00:00+00:00",
            cook_count=2,
        )
    )
    await entry.runtime_data.async_save()
    state = hass.states.get("sensor.cookit_recipes_recently_cooked")
    assert state.state == "Alpha"
    assert state.attributes["recent"][0]["cook_count"] == 2
