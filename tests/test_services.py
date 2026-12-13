"""Tests for all service actions."""

from __future__ import annotations

import pytest
from custom_components.cookit_recipes.const import (
    CONF_EXCLUDE_WATER,
    DOMAIN,
    SERVICE_EXPORT_DATA,
    SERVICE_GET_RECIPE,
    SERVICE_GET_SHOPPING_LIST,
    SERVICE_IMPORT_DATA,
    SERVICE_IMPORT_RECIPE,
    SERVICE_LIST_RECIPES,
    SERVICE_REMOVE_RECIPE,
    SERVICE_SET_VARIANT,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from tests.helpers import (
    SECOND_SOURCE_ID,
    SECOND_URL,
    SHARE_URL,
    SOURCE_ID,
    VARIANT_ID,
    make_share_html,
    setup_entry,
)


async def _import(hass, url: str = SHARE_URL) -> dict:
    return await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": url},
        blocking=True,
        return_response=True,
    )


async def test_import_get_and_list(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())

    result = await _import(hass)
    assert result["name"] == "Champignons mit Knoblauchsauce"
    assert result["source_id"] == SOURCE_ID
    assert result["created"] is True
    assert result["updated"] is False

    result = await _import(hass)
    assert result["created"] is False
    assert result["updated"] is True

    recipe = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_RECIPE,
        {"name": "champignons mit knoblauchsauce"},
        blocking=True,
        return_response=True,
    )
    assert recipe["source_id"] == SOURCE_ID
    assert recipe["ingredients"] == ["1 Zwiebel", "800 ml Wasser", "2 Prisen Salz"]

    by_source = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_RECIPE,
        {"source_id": SOURCE_ID},
        blocking=True,
        return_response=True,
    )
    assert by_source["name"] == "Champignons mit Knoblauchsauce"

    listed = await hass.services.async_call(
        DOMAIN,
        SERVICE_LIST_RECIPES,
        {"query": "champ"},
        blocking=True,
        return_response=True,
    )
    assert listed["count"] == 1
    assert listed["recipes"][0]["source_id"] == SOURCE_ID

    everything = await hass.services.async_call(
        DOMAIN,
        SERVICE_LIST_RECIPES,
        {},
        blocking=True,
        return_response=True,
    )
    assert everything["count"] == 1


async def test_invalid_url_and_fetch_error(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    with pytest.raises(ServiceValidationError):
        await _import(hass, "https://example.com/a/b")

    aioclient_mock.get(SHARE_URL, status=503)
    with pytest.raises(HomeAssistantError):
        await _import(hass)


async def test_get_recipe_errors(hass) -> None:
    await setup_entry(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RECIPE,
            {},
            blocking=True,
            return_response=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RECIPE,
            {"name": "missing"},
            blocking=True,
            return_response=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RECIPE,
            {"name": "x", "source_id": SOURCE_ID},
            blocking=True,
            return_response=True,
        )


async def test_set_variant_known_and_pending(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())

    pending = await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": SOURCE_ID, "variant_id": VARIANT_ID},
        blocking=True,
        return_response=True,
    )
    assert pending["known"] is False
    assert pending["name"] is None

    await _import(hass)
    recipe = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_RECIPE,
        {"source_id": SOURCE_ID},
        blocking=True,
        return_response=True,
    )
    assert recipe["variants"] == {"cookit": VARIANT_ID}

    known = await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": SOURCE_ID, "variant_id": "other", "appliance": "second"},
        blocking=True,
        return_response=True,
    )
    assert known["known"] is True
    assert known["name"] == "Champignons mit Knoblauchsauce"


async def test_shopping_list(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    aioclient_mock.get(SECOND_URL, text=make_share_html(name="Biryani", source_id=SECOND_SOURCE_ID))
    await _import(hass)
    await _import(hass, SECOND_URL)

    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_SHOPPING_LIST,
        {"recipes": ["Champignons mit Knoblauchsauce", "Biryani", "Missing"]},
        blocking=True,
        return_response=True,
    )
    assert result["recipes"] == ["Champignons mit Knoblauchsauce", "Biryani"]
    assert result["missing"] == ["Missing"]
    assert "800 ml Wasser" not in result["ingredients"]
    assert result["ingredients"].count("2 Prisen Salz") == 1
    assert result["excluded"] == ["800 ml Wasser", "800 ml Wasser"]

    included = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_SHOPPING_LIST,
        {"recipes": ["Champignons mit Knoblauchsauce"], "exclude_water": False},
        blocking=True,
        return_response=True,
    )
    assert "800 ml Wasser" in included["ingredients"]


async def test_remove_recipe(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await _import(hass)

    removed = await hass.services.async_call(
        DOMAIN,
        SERVICE_REMOVE_RECIPE,
        {"name": "Champignons mit Knoblauchsauce"},
        blocking=True,
        return_response=True,
    )
    assert removed["source_id"] == SOURCE_ID

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_REMOVE_RECIPE,
            {"source_id": SOURCE_ID},
            blocking=True,
            return_response=True,
        )


async def test_export_and_import_roundtrip(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await _import(hass)

    exported = await hass.services.async_call(
        DOMAIN,
        SERVICE_EXPORT_DATA,
        {},
        blocking=True,
        return_response=True,
    )
    assert exported["recipes"][0]["name"] == "Champignons mit Knoblauchsauce"

    await hass.services.async_call(
        DOMAIN,
        SERVICE_REMOVE_RECIPE,
        {"source_id": SOURCE_ID},
        blocking=True,
    )
    imported = await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_DATA,
        {"data": exported},
        blocking=True,
        return_response=True,
    )
    assert imported["created"] == 1


async def test_import_legacy(hass) -> None:
    await setup_entry(hass)
    legacy = {
        "rezepte": {
            "Altes Rezept": {
                "portionen": 4,
                "portionsart": "Portionen",
                "zeit_min": 10,
                "gesamt_min": 30,
                "zutaten": ["1 Ei", "200 g Mehl"],
            }
        },
        "links": {"Altes Rezept": {"quelle": SOURCE_ID, "link": "https://example.invalid"}},
        "ids": {"Altes Rezept": {"quelle": SOURCE_ID, "variante": VARIANT_ID}},
    }
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_DATA,
        {"data": legacy},
        blocking=True,
        return_response=True,
    )
    assert result["created"] == 1
    recipe = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_RECIPE,
        {"name": "Altes Rezept"},
        blocking=True,
        return_response=True,
    )
    assert recipe["variants"] == {"cookit": VARIANT_ID}
    assert recipe["ingredients"] == ["1 Ei", "200 g Mehl"]


async def test_import_invalid_data(hass) -> None:
    await setup_entry(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_IMPORT_DATA,
            {"data": {"recipes": [{"foo": "bar"}]}},
            blocking=True,
            return_response=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_IMPORT_DATA,
            {"data": {"foo": "bar"}},
            blocking=True,
            return_response=True,
        )


async def test_shopping_list_options_override(hass, aioclient_mock) -> None:
    await setup_entry(hass, options={CONF_EXCLUDE_WATER: True})
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await _import(hass)
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_SHOPPING_LIST,
        {"recipes": ["Champignons mit Knoblauchsauce"], "exclude_water": False},
        blocking=True,
        return_response=True,
    )
    assert "800 ml Wasser" in result["ingredients"]
