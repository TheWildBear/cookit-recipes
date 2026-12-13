"""Tests for diagnostics."""

from __future__ import annotations

from custom_components.cookit_recipes.const import DOMAIN, SERVICE_IMPORT_RECIPE
from custom_components.cookit_recipes.diagnostics import (
    async_get_config_entry_diagnostics,
)

from tests.helpers import SHARE_URL, make_share_html, setup_entry


async def test_diagnostics(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert data["recipe_count"] == 1
    assert data["recipes"][0]["name"] == "Champignons mit Knoblauchsauce"
    assert data["recipes"][0]["ingredient_count"] == 3
    assert data["options"]["exclude_water"] is True
