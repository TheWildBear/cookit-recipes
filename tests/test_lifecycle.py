"""Tests for repair lifecycle, persistence and migration edge cases."""

from __future__ import annotations

from custom_components.cookit_recipes import async_remove_entry
from custom_components.cookit_recipes.const import (
    CONF_INITIAL_IMPORTED,
    CONF_INITIAL_URL,
    DOMAIN,
    ISSUE_INITIAL_IMPORT,
    SERVICE_GET_SHOPPING_LIST,
    SERVICE_IMPORT_DATA,
    SERVICE_IMPORT_RECIPE,
    SERVICE_SET_VARIANT,
)
from custom_components.cookit_recipes.models import Detection, RecipeRecord
from custom_components.cookit_recipes.store import RecipeStore
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from tests.helpers import (
    SECOND_SOURCE_ID,
    SECOND_URL,
    SHARE_URL,
    SOURCE_ID,
    VARIANT_ID,
    make_share_html,
    setup_entry,
)

UNKNOWN_SOURCE = "cdd173e2-2d71-4646-9dcc-be4508afb346"
UNKNOWN_VARIANT = "df5a717d-5548-4afa-addb-b646f21da1b0"


def _issue_key(entry_id: str) -> tuple[str, str]:
    return (DOMAIN, f"{ISSUE_INITIAL_IMPORT}_{entry_id}")


async def test_successful_import_clears_issue(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, status=500)
    entry = await setup_entry(hass, data={CONF_INITIAL_URL: SHARE_URL})
    issues = ir.async_get(hass).issues
    assert _issue_key(entry.entry_id) in issues

    aioclient_mock.get(SECOND_URL, text=make_share_html(name="Biryani", source_id=SECOND_SOURCE_ID))
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SECOND_URL},
        blocking=True,
    )
    assert _issue_key(entry.entry_id) not in ir.async_get(hass).issues


async def test_initial_import_is_not_repeated(hass, monkeypatch) -> None:
    async def _boom(*args, **kwargs):
        raise AssertionError("initial URL must not be fetched again")

    monkeypatch.setattr("custom_components.cookit_recipes.async_fetch_recipe", _boom)
    entry = await setup_entry(
        hass,
        data={CONF_INITIAL_URL: SHARE_URL, CONF_INITIAL_IMPORTED: True},
    )
    assert entry.runtime_data.data.recipes == {}


async def test_initial_import_parse_error_creates_issue(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, text=make_share_html(include_recipe=False))
    entry = await setup_entry(hass, data={CONF_INITIAL_URL: SHARE_URL})
    assert _issue_key(entry.entry_id) in ir.async_get(hass).issues


async def test_remove_entry_deletes_issue(hass) -> None:
    entry = await setup_entry(hass)
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_INITIAL_IMPORT}_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="initial_import_failed",
    )
    assert _issue_key(entry.entry_id) in ir.async_get(hass).issues
    await async_remove_entry(hass, entry)
    assert _issue_key(entry.entry_id) not in ir.async_get(hass).issues


async def test_pending_variant_survives_store_reload(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.set_variant(UNKNOWN_SOURCE, UNKNOWN_VARIANT)
    await store.async_save()

    reloaded = RecipeStore(hass)
    await reloaded.async_load()
    assert reloaded.pending_variants == {UNKNOWN_SOURCE: {"cookit": UNKNOWN_VARIANT}}


async def test_detection_and_last_import_survive_reload(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.upsert(RecipeRecord(source_id=SOURCE_ID, name="X", ingredients=("1 Ei",)))
    store.set_detection(
        Detection(
            source_id=SOURCE_ID,
            variant_id=VARIANT_ID,
            appliance="cookit",
            name="X",
            detected_at="2026-12-13T10:00:00+00:00",
        )
    )
    await store.async_save()

    reloaded = RecipeStore(hass)
    await reloaded.async_load()
    assert reloaded.last_import is not None
    assert reloaded.snapshot().last_detected is not None
    assert reloaded.snapshot().last_detected.name == "X"


async def test_legacy_import_multi_recipe_and_idempotent(hass) -> None:
    await setup_entry(hass)
    legacy = {
        "rezepte": {
            "One": {"portionen": 4, "zeit_min": 5, "gesamt_min": 10, "zutaten": ["1 Ei"]},
            "Two": {"portionen": 2, "zeit_min": 3, "gesamt_min": 4, "zutaten": ["2 Eier"]},
        },
        "links": {
            "One": {"quelle": SOURCE_ID},
            "Two": {"quelle": SECOND_SOURCE_ID},
        },
        "ids": {
            "One": {"quelle": SOURCE_ID, "variante": VARIANT_ID},
            "Two": {"quelle": SECOND_SOURCE_ID, "variante": ""},
        },
    }
    first = await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_DATA,
        {"data": legacy},
        blocking=True,
        return_response=True,
    )
    assert first == {"created": 2, "updated": 0}

    second = await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_DATA,
        {"data": legacy},
        blocking=True,
        return_response=True,
    )
    assert second == {"created": 0, "updated": 2}


async def test_import_export_restores_pending_and_detection(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.upsert(RecipeRecord(source_id=SOURCE_ID, name="X", ingredients=("1 Ei",)))
    store.set_variant(UNKNOWN_SOURCE, UNKNOWN_VARIANT)
    store.set_detection(
        Detection(
            source_id=SOURCE_ID,
            variant_id=VARIANT_ID,
            appliance="cookit",
            name=None,
            detected_at="2026-12-13T10:00:00+00:00",
        )
    )
    exported = store.export()

    restored = RecipeStore(hass)
    await restored.async_load()
    assert restored.import_export(exported) == (1, 0)
    assert restored.pending_variants == {UNKNOWN_SOURCE: {"cookit": UNKNOWN_VARIANT}}
    assert restored.snapshot().last_detected is not None
    assert restored.snapshot().last_detected.name == "X"


async def test_sensor_count_after_enabling_and_import(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass)
    registry = er.async_get(hass)
    entity = registry.async_get("sensor.cookit_recipes_recipe_count")
    assert entity is not None
    registry.async_update_entity("sensor.cookit_recipes_recipe_count", disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.cookit_recipes_recipe_count").state == "0"

    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.cookit_recipes_recipe_count").state == "1"


async def test_last_import_timestamp(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    state = hass.states.get("sensor.cookit_recipes_last_import")
    assert dt_util.parse_datetime(state.state) is not None


async def test_detection_name_is_filled_after_import(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": SOURCE_ID, "variant_id": VARIANT_ID},
        blocking=True,
    )
    assert hass.states.get("sensor.cookit_recipes_last_detected_recipe").state == "unknown"

    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    state = hass.states.get("sensor.cookit_recipes_last_detected_recipe")
    assert state.state == "Champignons mit Knoblauchsauce"
    assert state.attributes["source_id"] == SOURCE_ID


async def test_device_and_unique_ids(hass) -> None:
    entry = await setup_entry(hass)
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    assert device is not None
    registry = er.async_get(hass)
    for entity_id, unique_suffix in (
        ("sensor.cookit_recipes_last_detected_recipe", "last_recipe"),
        ("sensor.cookit_recipes_last_import", "last_import"),
    ):
        entity = registry.async_get(entity_id)
        assert entity is not None
        assert entity.unique_id == f"{entry.entry_id}_{unique_suffix}"


async def test_shopping_list_empty_and_duplicates(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    empty = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_SHOPPING_LIST,
        {"recipes": []},
        blocking=True,
        return_response=True,
    )
    assert empty["ingredients"] == []

    duplicates = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_SHOPPING_LIST,
        {"recipes": ["Champignons mit Knoblauchsauce", "Champignons mit Knoblauchsauce"]},
        blocking=True,
        return_response=True,
    )
    assert duplicates["recipes"] == ["Champignons mit Knoblauchsauce"]
