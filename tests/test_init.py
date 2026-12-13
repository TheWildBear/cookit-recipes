"""Tests for setup, unload and the initial import."""

from __future__ import annotations

from custom_components.cookit_recipes.const import (
    CONF_EXCLUDE_WATER,
    CONF_INITIAL_URL,
    DOMAIN,
    ISSUE_INITIAL_IMPORT,
    SERVICE_IMPORT_RECIPE,
)
from homeassistant.helpers import issue_registry as ir

from tests.helpers import SHARE_URL, make_share_html, setup_entry


async def test_setup_and_unload(hass) -> None:
    entry = await setup_entry(hass)
    assert entry.state.name == "LOADED"
    assert entry.runtime_data is not None
    assert hass.services.has_service(DOMAIN, SERVICE_IMPORT_RECIPE)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state.name == "NOT_LOADED"


async def test_initial_import(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    entry = await setup_entry(hass, data={CONF_INITIAL_URL: SHARE_URL})
    assert len(entry.runtime_data.data.recipes) == 1
    assert entry.data["initial_imported"] is True


async def test_initial_import_failure_creates_issue(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, status=500)
    entry = await setup_entry(hass, data={CONF_INITIAL_URL: SHARE_URL})
    assert not entry.runtime_data.data.recipes
    issue = ir.async_get(hass).issues.get((DOMAIN, f"{ISSUE_INITIAL_IMPORT}_{entry.entry_id}"))
    assert issue is not None
    assert issue.translation_key == "initial_import_failed"
    assert entry.data["initial_imported"] is True


async def test_services_registered_once(hass) -> None:
    await setup_entry(hass)
    for service in (
        SERVICE_IMPORT_RECIPE,
        "get_recipe",
        "list_recipes",
        "set_variant",
        "get_shopping_list",
        "remove_recipe",
        "export_data",
        "import_data",
    ):
        assert hass.services.has_service(DOMAIN, service)


async def test_options_are_used_for_shopping_list(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    entry = await setup_entry(hass, options={CONF_EXCLUDE_WATER: False})
    await hass.services.async_call(
        DOMAIN,
        "import_recipe",
        {"url": SHARE_URL},
        blocking=True,
    )
    result = await hass.services.async_call(
        DOMAIN,
        "get_shopping_list",
        {"recipes": ["Champignons mit Knoblauchsauce"]},
        blocking=True,
        return_response=True,
    )
    assert "800 ml Wasser" in result["ingredients"]
    assert entry.options[CONF_EXCLUDE_WATER] is False
