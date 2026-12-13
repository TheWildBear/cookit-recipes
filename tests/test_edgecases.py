"""Additional edge-case tests to keep every module above 95 % coverage."""

from __future__ import annotations

import base64
import json
from unittest.mock import MagicMock

import aiohttp
import pytest
from custom_components.cookit_recipes import async_remove_entry, async_setup_entry
from custom_components.cookit_recipes.api import (
    RecipeFetchError,
    RecipeParseError,
    async_fetch_recipe,
    parse_share_page,
)
from custom_components.cookit_recipes.const import (
    CONF_EXCLUDE_WATER,
    DOMAIN,
    SERVICE_GET_RECIPE,
    SERVICE_IMPORT_DATA,
    STORAGE_KEY,
    STORAGE_VERSION,
)
from custom_components.cookit_recipes.coordinator import CookitRecipesCoordinator
from custom_components.cookit_recipes.models import Detection, RecipeRecord
from custom_components.cookit_recipes.sensor import (
    CookitRecipesCountSensor,
    CookitRecipesLastImportSensor,
    CookitRecipesLastRecipeSensor,
)
from custom_components.cookit_recipes.store import RecipeStore, StoreError
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store
from pytest_homeassistant_custom_component.common import MockConfigEntry

from tests.helpers import SHARE_URL, SOURCE_ID, VARIANT_ID, make_share_html, setup_entry


async def test_setup_store_error_raises_not_ready(hass, monkeypatch) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={CONF_EXCLUDE_WATER: True})

    async def _fail(self) -> None:
        raise StoreError("broken")

    monkeypatch.setattr(RecipeStore, "async_load", _fail)
    with pytest.raises(ConfigEntryNotReady):
        await async_setup_entry(hass, entry)


async def test_remove_entry(hass) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={CONF_EXCLUDE_WATER: True})
    await async_remove_entry(hass, entry)


async def test_api_og_url_without_query() -> None:
    html = make_share_html(include_og_url=False) + (
        '<meta property="og:url" content="https://qr.home-connect.com/">'
    )
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_api_invalid_utf8_payload() -> None:
    payload = base64.b64encode(b"\xff\xfe").decode()
    html = make_share_html(include_og_url=False) + (
        f'<meta property="og:url" content="https://qr.home-connect.com/?{payload}">'
    )
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_api_empty_ingredients_after_filter() -> None:
    with pytest.raises(RecipeParseError):
        parse_share_page(make_share_html(ingredients=["", "   "]), SHARE_URL)


async def test_api_non_dict_json_ld_candidate() -> None:
    payload = json.dumps([1, {"@type": "Recipe"}])
    html = make_share_html(include_recipe=False) + (
        f'<script type="application/ld+json">{payload}</script>'
    )
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_api_client_error(hass) -> None:
    session = MagicMock()
    session.get.side_effect = aiohttp.ClientError("boom")
    with pytest.raises(RecipeFetchError):
        await async_fetch_recipe(session, SHARE_URL)


async def test_api_timeout(hass) -> None:
    session = MagicMock()
    session.get.side_effect = TimeoutError()
    with pytest.raises(RecipeFetchError):
        await async_fetch_recipe(session, SHARE_URL)


async def test_api_redirect_other_host(hass) -> None:
    class Content:
        async def iter_chunked(self, size):
            yield b"hello"

    class Response:
        status = 200
        url = "https://example.com/nope"
        content = Content()

    class Request:
        async def __aenter__(self):
            return Response()

        async def __aexit__(self, *args):
            return False

    session = MagicMock()
    session.get.return_value = Request()
    with pytest.raises(RecipeFetchError):
        await async_fetch_recipe(session, SHARE_URL)


@pytest.mark.parametrize(
    "payload",
    [
        {"source_id": SOURCE_ID, "name": "X", "ingredients": [], "language": 1},
        {"source_id": SOURCE_ID, "name": "X", "ingredients": [], "total_minutes": "x"},
        {"source_id": SOURCE_ID, "name": "X", "ingredients": [], "variants": []},
        {"source_id": SOURCE_ID, "name": "X", "ingredients": [], "variants": {"a": 1}},
        {"source_id": SOURCE_ID, "name": "X", "ingredients": [], "image": 1},
    ],
)
async def test_recipe_record_more_invalid(payload) -> None:
    with pytest.raises((TypeError, ValueError)):
        RecipeRecord.from_dict(payload)


async def test_detection_invalid() -> None:
    with pytest.raises((TypeError, ValueError)):
        Detection.from_dict({"source_id": SOURCE_ID})


async def test_count_sensor_properties(hass) -> None:
    entry = await setup_entry(hass)
    sensor = CookitRecipesCountSensor(entry.runtime_data, entry.entry_id)
    assert sensor.native_value == 0
    assert sensor.extra_state_attributes == {"pending_variants": 0}
    last_import = CookitRecipesLastImportSensor(entry.runtime_data, entry.entry_id)
    assert last_import.native_value is None
    last_recipe = CookitRecipesLastRecipeSensor(entry.runtime_data, entry.entry_id)
    assert last_recipe.native_value == "none"
    assert last_recipe.extra_state_attributes == {}


async def test_service_not_loaded(hass) -> None:
    entry = await setup_entry(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RECIPE,
            {"source_id": SOURCE_ID},
            blocking=True,
            return_response=True,
        )


async def test_import_data_non_dict_entry(hass) -> None:
    await setup_entry(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_IMPORT_DATA,
            {"data": [1]},
            blocking=True,
            return_response=True,
        )


async def test_list_recipes_no_match(hass) -> None:
    await setup_entry(hass)
    result = await hass.services.async_call(
        DOMAIN,
        "list_recipes",
        {"query": "nothing"},
        blocking=True,
        return_response=True,
    )
    assert result["count"] == 0


async def test_store_load_pending_edge_cases(hass) -> None:

    raw = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    await raw.async_save(
        {
            "recipes": {"x": {"source_id": SOURCE_ID, "name": "X", "ingredients": ["1 Ei"]}},
            "pending_variants": {"a": {"cookit": ""}, "b": {"cookit": VARIANT_ID}},
        }
    )
    store = RecipeStore(hass)
    await store.async_load()
    assert store.pending_variants == {"b": {"cookit": VARIANT_ID}}


async def test_store_resolve_duplicates(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    first = RecipeRecord(source_id=SOURCE_ID, name="Same", ingredients=("1 Ei",))
    second = RecipeRecord(
        source_id="57247780-7e25-43d1-aff9-12674ea15c2d", name="Same", ingredients=("1 Ei",)
    )
    store.upsert(second)
    store.upsert(first)
    assert store.resolve(name="same") in (first, second)


async def test_store_import_existing_empty_imported_at(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    record = RecipeRecord(source_id=SOURCE_ID, name="X", ingredients=("1 Ei",))
    store.upsert(record)
    store.recipes[SOURCE_ID].imported_at = ""
    assert store.upsert(RecipeRecord(source_id=SOURCE_ID, name="Y", ingredients=("1 Ei",))) == (
        False,
        True,
    )
    assert store.recipes[SOURCE_ID].imported_at


async def test_store_import_legacy_non_dict_links(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    created, updated = store.import_legacy(
        {
            "rezepte": {},
            "links": [],
            "ids": [],
        }
    )
    assert (created, updated) == (0, 0)


async def test_api_missing_ingredient_list() -> None:
    recipe = {
        "@type": "Recipe",
        "name": "X",
        "prepTime": "PT1M",
        "totalTime": "PT2M",
        "recipeYield": "4 Portionen",
    }
    html = make_share_html(include_recipe=False) + (
        f'<script type="application/ld+json">{json.dumps(recipe)}</script>'
    )
    with pytest.raises(RecipeParseError):
        parse_share_page(html, SHARE_URL)


async def test_remove_recipe_both_selectors(hass) -> None:
    await setup_entry(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "remove_recipe",
            {"name": "X", "source_id": SOURCE_ID},
            blocking=True,
            return_response=True,
        )


async def test_store_load_non_dict(hass) -> None:

    raw = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    await raw.async_save(["not", "a", "dict"])
    store = RecipeStore(hass)
    with pytest.raises(StoreError):
        await store.async_load()


async def test_store_load_pending_not_dict(hass) -> None:

    raw = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    await raw.async_save({"pending_variants": []})
    store = RecipeStore(hass)
    with pytest.raises(StoreError):
        await store.async_load()


async def test_store_last_import_property(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    assert store.last_import is None
    store.upsert(RecipeRecord(source_id=SOURCE_ID, name="X", ingredients=("1 Ei",)))
    assert store.last_import is not None


async def test_store_update_with_variants(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.upsert(RecipeRecord(source_id=SOURCE_ID, name="X", ingredients=("1 Ei",)))
    assert store.upsert(
        RecipeRecord(
            source_id=SOURCE_ID,
            name="Y",
            ingredients=("1 Ei",),
            variants={"cookit": VARIANT_ID},
        )
    ) == (False, True)
    assert store.recipes[SOURCE_ID].variants == {"cookit": VARIANT_ID}


async def test_store_import_legacy_no_book(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    with pytest.raises(TypeError):
        store.import_legacy({"foo": "bar"})


async def test_store_import_legacy_link_fallback_and_bad_ingredients(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    created, updated = store.import_legacy(
        {
            "rezepte": {
                "Via link": {"zutaten": ["1 Ei"]},
                "Bad ingredients": {"zutaten": "nope"},
            },
            "links": {
                "Via link": {"quelle": SOURCE_ID},
                "Bad ingredients": {"quelle": SOURCE_ID},
            },
        }
    )
    assert (created, updated) == (1, 0)
    assert store.recipes[SOURCE_ID].name == "Via link"


async def test_coordinator_empty_paths(hass) -> None:

    coordinator = CookitRecipesCoordinator(hass)
    await coordinator.async_load()
    assert await coordinator.async_remove_recipe("missing") is None
    assert await coordinator.async_import_records([]) == (0, 0)
    assert await coordinator.async_import_legacy({"rezepte": {}}) == (0, 0)
    assert coordinator.export()["recipes"] == []


async def test_import_data_empty_records(hass) -> None:
    await setup_entry(hass)
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_DATA,
        {"data": {"recipes": []}},
        blocking=True,
        return_response=True,
    )
    assert result == {"created": 0, "updated": 0}


async def test_import_export_service_list(hass) -> None:
    await setup_entry(hass)
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_DATA,
        {
            "data": [
                {
                    "source_id": SOURCE_ID,
                    "name": "List Recipe",
                    "ingredients": ["1 Ei"],
                }
            ]
        },
        blocking=True,
        return_response=True,
    )
    assert result == {"created": 1, "updated": 0}


async def test_import_export_invalid_shapes(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    with pytest.raises(TypeError):
        store.import_export({"recipes": "no"})
    with pytest.raises(TypeError):
        store.import_export({"recipes": [1]})


async def test_import_export_pending_and_detection_variants(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    exported = {
        "recipes": [
            {
                "source_id": SOURCE_ID,
                "name": "X",
                "ingredients": ["1 Ei"],
                "variants": {},
            }
        ],
        "pending_variants": {
            SOURCE_ID: {"cookit": VARIANT_ID},
            "bad": "not-a-dict",
            "empty": {"cookit": ""},
        },
        "last_detected": {"source_id": SOURCE_ID},
    }
    assert store.import_export(exported) == (1, 0)
    assert store.recipes[SOURCE_ID].variants == {"cookit": VARIANT_ID}
    assert store.snapshot().last_detected is None


async def test_coordinator_import_records_writes(hass) -> None:
    coordinator = CookitRecipesCoordinator(hass)
    await coordinator.async_load()
    record = RecipeRecord(source_id=SOURCE_ID, name="X", ingredients=("1 Ei",))
    assert await coordinator.async_import_records([record]) == (1, 0)


async def test_import_export_detection_unknown_source(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.import_export(
        {
            "recipes": [],
            "last_detected": {
                "source_id": SOURCE_ID,
                "variant_id": VARIANT_ID,
                "appliance": "cookit",
                "name": None,
            },
        }
    )
    assert store.snapshot().last_detected is not None
    assert store.snapshot().last_detected.name is None
