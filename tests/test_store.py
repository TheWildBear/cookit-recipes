"""Tests for the recipe store and data models."""

from __future__ import annotations

from datetime import timedelta

import pytest
from custom_components.cookit_recipes.const import STORAGE_KEY, STORAGE_VERSION
from custom_components.cookit_recipes.models import Detection, RecipeRecord
from custom_components.cookit_recipes.store import RecipeStore, StoreError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from tests.helpers import SOURCE_ID, VARIANT_ID


def make_record(**overrides) -> RecipeRecord:
    values = {
        "source_id": SOURCE_ID,
        "name": "Test Recipe",
        "ingredients": ("1 Ei",),
        "servings": 4,
        "servings_type": "Portionen",
        "prep_minutes": 5,
        "total_minutes": 20,
        "share_code": "ua1438f4",
        "share_url": "https://home-connect.recipes/ua1438f4/test",
        "app_link": "https://qr.home-connect.com/?x",
        "language": "de",
        "image": "https://example.invalid/x.jpg",
    }
    values.update(overrides)
    return RecipeRecord(**values)


async def test_recipe_record_roundtrip() -> None:
    record = make_record(variants={"cookit": VARIANT_ID})
    restored = RecipeRecord.from_dict(record.to_dict())
    assert restored == record


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"source_id": SOURCE_ID},
        {"source_id": SOURCE_ID, "name": " ", "ingredients": []},
        {"source_id": SOURCE_ID, "name": "X", "ingredients": "no-list"},
        {"source_id": SOURCE_ID, "name": "X", "ingredients": ["ok", 1]},
        {"source_id": SOURCE_ID, "name": "X", "ingredients": [], "servings": True},
        {"source_id": SOURCE_ID, "name": "X", "ingredients": [], "variants": []},
    ],
)
async def test_recipe_record_invalid(payload) -> None:
    with pytest.raises((TypeError, ValueError)):
        RecipeRecord.from_dict(payload)


async def test_detection_roundtrip() -> None:
    detection = Detection(
        source_id=SOURCE_ID,
        variant_id=VARIANT_ID,
        appliance="cookit",
        name="Test",
        detected_at="2026-12-13T10:00:00+00:00",
    )
    assert Detection.from_dict(detection.to_dict()) == detection


async def test_store_roundtrip(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    assert store.recipes == {}

    record = make_record(variants={"cookit": VARIANT_ID})
    assert store.upsert(record) == (True, False)
    await store.async_save()

    reloaded = RecipeStore(hass)
    await reloaded.async_load()
    assert reloaded.recipes[SOURCE_ID].name == "Test Recipe"
    assert reloaded.recipes[SOURCE_ID].variants == {"cookit": VARIANT_ID}


async def test_store_update_preserves_variants(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.upsert(make_record(variants={"cookit": VARIANT_ID}))
    assert store.upsert(make_record(name="Renamed", variants={})) == (False, True)
    assert store.recipes[SOURCE_ID].name == "Renamed"
    assert store.recipes[SOURCE_ID].variants == {"cookit": VARIANT_ID}
    assert store.recipes[SOURCE_ID].imported_at


async def test_store_pending_variant(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    assert store.set_variant(SOURCE_ID, VARIANT_ID) == (False, None)
    assert store.upsert(make_record()) == (True, False)
    assert store.recipes[SOURCE_ID].variants == {"cookit": VARIANT_ID}

    assert store.set_variant(SOURCE_ID, "second", "appliance2") == (True, "Test Recipe")
    assert store.recipes[SOURCE_ID].variants["appliance2"] == "second"


async def test_store_resolve_and_remove(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    record = make_record()
    store.upsert(record)
    assert store.resolve(name="test recipe") == record
    assert store.resolve(source_id=SOURCE_ID) == record
    assert store.resolve(name="missing") is None
    assert store.resolve() is None
    assert store.remove(SOURCE_ID) == record
    assert store.remove(SOURCE_ID) is None


async def test_store_detection_and_export(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.upsert(make_record())
    detection = Detection(
        source_id=SOURCE_ID,
        variant_id=VARIANT_ID,
        appliance="cookit",
        name="Test Recipe",
    )
    store.set_detection(detection)
    exported = store.export()
    assert exported["recipes"][0]["name"] == "Test Recipe"
    assert exported["last_detected"]["name"] == "Test Recipe"


async def test_store_load_malformed(hass) -> None:
    raw = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    await raw.async_save({"recipes": "not-an-object"})
    store = RecipeStore(hass)
    with pytest.raises(StoreError):
        await store.async_load()


async def test_store_load_skips_bad_entries(hass) -> None:
    raw = Store(hass, STORAGE_VERSION, STORAGE_KEY)
    await raw.async_save(
        {
            "recipes": {"bad": {"foo": "bar"}, "also-bad": 1},
            "pending_variants": {"x": {"cookit": VARIANT_ID}, "y": 1},
            "last_detected": {"source_id": SOURCE_ID},
        }
    )
    store = RecipeStore(hass)
    await store.async_load()
    assert store.recipes == {}
    assert store.pending_variants == {"x": {"cookit": VARIANT_ID}}
    assert store.snapshot().last_detected is None


async def test_import_legacy_skips_incomplete(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    created, updated = store.import_legacy(
        {
            "rezepte": {
                "No source": {"zutaten": ["1 Ei"]},
                "No ingredients": {"zutaten": "bad"},
                "Good": {"zutaten": ["1 Ei"]},
                "Bad entry": "not-an-object",
                1: {"zutaten": ["1 Ei"]},
            },
            "links": {"Good": {"quelle": SOURCE_ID}},
            "ids": {"Good": {"quelle": SOURCE_ID, "variante": ""}},
        }
    )
    assert (created, updated) == (1, 0)
    assert store.recipes[SOURCE_ID].name == "Good"


async def test_recipe_record_drops_empty_variant() -> None:
    record = RecipeRecord.from_dict(
        {
            "source_id": SOURCE_ID,
            "name": "X",
            "ingredients": ["1 Ei"],
            "variants": {"cookit": "", "other": VARIANT_ID},
        }
    )
    assert record.variants == {"other": VARIANT_ID}


async def test_store_metadata_and_history(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    record = make_record()
    store.upsert(record)
    updated = store.set_metadata(
        SOURCE_ID, favorite=True, category="Hauptgericht", tags=["schnell", " vegetarisch "]
    )
    assert updated is not None
    assert updated.favorite is True
    assert updated.category == "Hauptgericht"
    assert updated.tags == ("schnell", "vegetarisch")

    cooked = store.mark_cooked(SOURCE_ID)
    assert cooked is not None
    assert cooked.cook_count == 1
    assert cooked.last_cooked_at

    assert store.should_notify_unknown("unknown-source") is True
    store.mark_unknown_notified("unknown-source")
    assert store.should_notify_unknown("unknown-source") is False
    store._notified_sources["unknown-source"] = (
        dt_util.utcnow() - timedelta(hours=25)
    ).isoformat()
    assert store.should_notify_unknown("unknown-source") is True
    store._notified_sources["bad"] = "not-a-date"
    assert store.should_notify_unknown("bad") is True

    assert store.set_metadata("missing") is None
    assert store.mark_cooked("missing") is None


async def test_store_preserves_metadata_on_update(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.upsert(
        make_record(
            favorite=True,
            tags=("tag",),
            category="Dessert",
            last_cooked_at="2026-12-14T10:00:00+00:00",
            cook_count=3,
        )
    )
    store.upsert(make_record(name="Updated"))
    record = store.recipes[SOURCE_ID]
    assert record.name == "Updated"
    assert record.favorite is True
    assert record.tags == ("tag",)
    assert record.category == "Dessert"
    assert record.cook_count == 3


async def test_store_notified_roundtrip_and_replace(hass) -> None:
    store = RecipeStore(hass)
    await store.async_load()
    store.upsert(make_record())
    store.mark_unknown_notified("pending-source")
    await store.async_save()

    reloaded = RecipeStore(hass)
    await reloaded.async_load()
    assert reloaded.should_notify_unknown("pending-source") is False

    exported = reloaded.export()
    other = RecipeStore(hass)
    await other.async_load()
    other.upsert(make_record(source_id="other", name="Other"))
    assert other.replace_from_export(exported) == (1, 0)
    assert list(other.recipes) == [SOURCE_ID]
