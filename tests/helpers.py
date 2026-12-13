"""Shared fixtures and HTML builders for the Cookit Recipes tests."""

from __future__ import annotations

import base64
import json
from typing import Any

from custom_components.cookit_recipes.const import CONF_EXCLUDE_WATER, DOMAIN
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

SHARE_CODE = "ua1438f4"
SHARE_URL = f"https://home-connect.recipes/{SHARE_CODE}/champignons-mit-knoblauchsauce"
SOURCE_ID = "134bb299-d3fd-45a1-97d2-e2b9370fa850"
VARIANT_ID = "840b35ca-8159-47bc-bee7-933a2238a734"

SECOND_CODE = "rkt63k9b"
SECOND_URL = f"https://home-connect.recipes/{SECOND_CODE}/indisches-chicken-biryani"
SECOND_SOURCE_ID = "57247780-7e25-43d1-aff9-12674ea15c2d"

DEFAULT_INGREDIENTS = ["1 Zwiebel", "800 ml Wasser", "2 Prisen Salz"]


def make_share_html(
    *,
    name: str = "Champignons mit Knoblauchsauce",
    source_id: str = SOURCE_ID,
    prep_time: str | None = "PT16M",
    total_time: str | None = "PT40M",
    yield_raw: str = "4 Portionen",
    ingredients: list[str] | None = None,
    locale: str = "de",
    include_locale: bool = True,
    recipe_type: Any = "Recipe",
    include_og_url: bool = True,
    include_recipe: bool = True,
) -> str:
    """Build a minimal share page that looks like home-connect.recipes."""
    payload = f"homeconnect://openRecipe?sourceId={source_id}&shared"
    og_url = "https://qr.home-connect.com/?" + base64.b64encode(payload.encode()).decode()
    recipe = {
        "@type": recipe_type,
        "name": name,
        "image": "https://example.invalid/recipe.jpg",
        "prepTime": prep_time,
        "totalTime": total_time,
        "recipeYield": yield_raw,
        "recipeIngredient": ingredients if ingredients is not None else DEFAULT_INGREDIENTS,
    }
    og_meta = f'<meta property="og:url" content="{og_url}">' if include_og_url else ""
    locale_meta = f'<meta property="og:locale" content="{locale}">' if include_locale else ""
    script = (
        f'<script type="application/ld+json">{json.dumps(recipe, ensure_ascii=False)}</script>'
        if include_recipe
        else ""
    )
    return (
        "<!DOCTYPE html><html><head>"
        f"<title>{name}</title>"
        f"{locale_meta}{og_meta}{script}"
        "</head><body></body></html>"
    )


async def setup_entry(
    hass: HomeAssistant,
    *,
    data: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
    entry_id: str = "cookit-recipes-test",
) -> MockConfigEntry:
    """Add and set up a recipe library entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Cookit Recipes",
        data=data or {},
        options=options or {CONF_EXCLUDE_WATER: True},
        entry_id=entry_id,
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
