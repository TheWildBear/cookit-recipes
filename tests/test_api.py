"""Tests for the share-page client and parser."""

from __future__ import annotations

import base64
import json

import pytest
from custom_components.cookit_recipes.api import (
    InvalidRecipeUrl,
    RecipeFetchError,
    RecipeParseError,
    async_fetch_recipe,
    build_app_link,
    minutes_from_duration,
    parse_share_page,
    parse_share_url,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from tests.helpers import SHARE_URL, SOURCE_ID, make_share_html


async def test_parse_share_url_normalizes() -> None:
    url, code = parse_share_url("https://home-connect.recipes/ua1438f4/champignons?foo=bar#frag")
    assert url == "https://home-connect.recipes/ua1438f4/champignons"
    assert code == "ua1438f4"


@pytest.mark.parametrize(
    "url",
    [
        "http://home-connect.recipes/ua1438f4/recipe",
        "https://example.com/ua1438f4/recipe",
        "https://home-connect.recipes/ua1438f4",
        "https://home-connect.recipes/ua1438f4/recipe/extra",
        "https://home-connect.recipes/short/recipe",
        "https://user:pass@home-connect.recipes/ua1438f4/recipe",
        "https://home-connect.recipes:8443/ua1438f4/recipe",
    ],
)
async def test_parse_share_url_invalid(url: str) -> None:
    with pytest.raises(InvalidRecipeUrl):
        parse_share_url(url)


async def test_build_app_link() -> None:
    link = build_app_link(SOURCE_ID)
    payload = base64.b64decode(link.split("?", 1)[1]).decode()
    assert payload == f"homeconnect://openRecipe?sourceId={SOURCE_ID}&shared"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        ("", None),
        ("PT16M", 16),
        ("PT1H40M", 100),
        ("P1DT2H3M", 1563),
        ("PT0M", 0),
        ("not-a-duration", None),
    ],
)
async def test_minutes_from_duration(value: str | None, expected: int | None) -> None:
    assert minutes_from_duration(value) == expected


async def test_parse_share_page() -> None:
    record = parse_share_page(make_share_html(), SHARE_URL)
    assert record.source_id == SOURCE_ID
    assert record.name == "Champignons mit Knoblauchsauce"
    assert record.ingredients == ("1 Zwiebel", "800 ml Wasser", "2 Prisen Salz")
    assert record.servings == 4
    assert record.servings_type == "Portionen"
    assert record.prep_minutes == 16
    assert record.total_minutes == 40
    assert record.share_code == "ua1438f4"
    assert record.share_url == SHARE_URL
    assert record.app_link.startswith("https://qr.home-connect.com/?")
    assert record.language == "de"
    assert record.image == "https://example.invalid/recipe.jpg"


async def test_parse_share_page_recipe_type_list() -> None:
    record = parse_share_page(make_share_html(recipe_type=["Recipe", "Thing"]), SHARE_URL)
    assert record.name


async def test_parse_share_page_pieces() -> None:
    record = parse_share_page(
        make_share_html(yield_raw="20 Stücke", prep_time=None, total_time="PT1H10M"),
        SHARE_URL,
    )
    assert record.servings == 20
    assert record.servings_type == "Stücke"
    assert record.prep_minutes is None
    assert record.total_minutes == 70


async def test_parse_share_page_empty_yield() -> None:
    record = parse_share_page(make_share_html(yield_raw=""), SHARE_URL)
    assert record.servings == 4
    assert record.servings_type == "Portionen"


@pytest.mark.parametrize(
    "html",
    [
        make_share_html(include_og_url=False),
        make_share_html(include_recipe=False),
        make_share_html(source_id="not-a-uuid"),
        make_share_html(name=""),
        make_share_html(ingredients=[]),
        make_share_html(recipe_type="Thing"),
    ],
)
async def test_parse_share_page_invalid(html: str) -> None:
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_parse_share_page_bad_base64() -> None:
    html = (
        '<meta property="og:url" content="https://qr.home-connect.com/?%%%">'
        f"{make_share_html(include_og_url=False)}"
    )
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_parse_share_page_no_source_id() -> None:
    payload = base64.b64encode(b"homeconnect://openRecipe?shared").decode()
    html = (
        f'<meta property="og:url" content="https://qr.home-connect.com/?{payload}">'
        f"{make_share_html(include_og_url=False)}"
    )
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_parse_share_page_not_open_recipe() -> None:
    payload = base64.b64encode(b"homeconnect://somethingElse?sourceId=x").decode()
    html = (
        f'<meta property="og:url" content="https://qr.home-connect.com/?{payload}">'
        f"{make_share_html(include_og_url=False)}"
    )
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_parse_share_page_invalid_json_ld_is_skipped() -> None:
    html = (
        make_share_html(include_recipe=False)
        + '<script type="application/ld+json">{not json}</script>'
        + f'<script type="application/ld+json">{json.dumps({"@type": "Recipe"})}</script>'
    )
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_async_fetch_recipe(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    record = await async_fetch_recipe(async_get_clientsession(hass), SHARE_URL)
    assert record.name == "Champignons mit Knoblauchsauce"


async def test_async_fetch_recipe_status(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, status=500)
    with pytest.raises(RecipeFetchError):
        await async_fetch_recipe(async_get_clientsession(hass), SHARE_URL)


async def test_async_fetch_recipe_empty(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, text="")
    with pytest.raises(RecipeFetchError):
        await async_fetch_recipe(async_get_clientsession(hass), SHARE_URL)


async def test_async_fetch_recipe_too_large(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, content=b"x" * (1_000_001))
    with pytest.raises(RecipeFetchError):
        await async_fetch_recipe(async_get_clientsession(hass), SHARE_URL)
