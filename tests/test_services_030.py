"""Tests for the 0.3.0 recipe features."""

from __future__ import annotations

import pytest
from custom_components.cookit_recipes.const import (
    CONF_TODO_ENTITY,
    CONF_WEEKPLAN_SELECTS,
    DOMAIN,
    SERVICE_ADD_TO_TODO,
    SERVICE_CREATE_BACKUP,
    SERVICE_FIND_DUPLICATES,
    SERVICE_LIST_RECIPES,
    SERVICE_REPAIR_LINKS,
    SERVICE_RESTORE_BACKUP,
    SERVICE_SET_RECIPE_META,
    SERVICE_SYNC_WEEKPLAN,
    SERVICE_VALIDATE_LINKS,
)
from custom_components.cookit_recipes.models import RecipeRecord
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.setup import async_setup_component

from tests.helpers import SHARE_URL, SOURCE_ID, make_share_html, setup_entry

OTHER_ID = "57247780-7e25-43d1-aff9-12674ea15c2d"


def _record(source_id: str = SOURCE_ID, name: str = "Test Recipe") -> RecipeRecord:
    return RecipeRecord(
        source_id=source_id,
        name=name,
        ingredients=("1 Ei", "2 Eier"),
        share_url=SHARE_URL,
        app_link="https://qr.home-connect.com/?x",
    )


async def test_list_filters_and_metadata(hass) -> None:
    entry = await setup_entry(hass)
    entry.runtime_data.store.upsert(_record(SOURCE_ID, "Alpha"))
    entry.runtime_data.store.upsert(_record(OTHER_ID, "Beta"))
    entry.runtime_data.store.set_metadata(
        SOURCE_ID, favorite=True, category="Hauptgericht", tags=["schnell"]
    )
    await entry.runtime_data.async_save()

    favorite = await hass.services.async_call(
        DOMAIN, SERVICE_LIST_RECIPES, {"favorite": True}, blocking=True, return_response=True
    )
    assert [item["name"] for item in favorite["recipes"]] == ["Alpha"]
    assert favorite["recipes"][0]["tags"] == ["schnell"]

    tagged = await hass.services.async_call(
        DOMAIN, SERVICE_LIST_RECIPES, {"tag": "SCHNELL"}, blocking=True, return_response=True
    )
    assert tagged["count"] == 1
    category = await hass.services.async_call(
        DOMAIN,
        SERVICE_LIST_RECIPES,
        {"category": "Hauptgericht"},
        blocking=True,
        return_response=True,
    )
    assert category["count"] == 1
    no_variant = await hass.services.async_call(
        DOMAIN,
        SERVICE_LIST_RECIPES,
        {"has_variant": False},
        blocking=True,
        return_response=True,
    )
    assert no_variant["count"] == 2


async def test_set_recipe_meta(hass) -> None:
    entry = await setup_entry(hass)
    entry.runtime_data.store.upsert(_record())
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_RECIPE_META,
        {
            "source_id": SOURCE_ID,
            "favorite": True,
            "category": "Dessert",
            "tags": ["süß"],
        },
        blocking=True,
        return_response=True,
    )
    assert result["favorite"] is True
    assert result["category"] == "Dessert"
    assert result["tags"] == ["süß"]

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_RECIPE_META,
            {"source_id": SOURCE_ID, "category": "Invalid"},
            blocking=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, SERVICE_SET_RECIPE_META, {}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_RECIPE_META,
            {"source_id": "missing"},
            blocking=True,
        )


async def test_find_duplicates(hass) -> None:
    entry = await setup_entry(hass)
    entry.runtime_data.store.upsert(_record(SOURCE_ID, "Test-Recipe"))
    entry.runtime_data.store.upsert(_record(OTHER_ID, "Test Recipe"))
    result = await hass.services.async_call(
        DOMAIN, SERVICE_FIND_DUPLICATES, {}, blocking=True, return_response=True
    )
    assert result["count"] == 1
    assert len(result["groups"][0]["recipes"]) == 2


async def test_validate_and_repair_links(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass)
    entry.runtime_data.store.upsert(_record())
    entry.runtime_data.store.upsert(
        RecipeRecord(source_id="no-url", name="No URL", ingredients=("1 Ei",))
    )
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    valid = await hass.services.async_call(
        DOMAIN, SERVICE_VALIDATE_LINKS, {}, blocking=True, return_response=True
    )
    assert valid["ok"] == 1
    assert valid["without_url"] == 1

    aioclient_mock.clear_requests()
    aioclient_mock.get(SHARE_URL, status=500)
    broken = await hass.services.async_call(
        DOMAIN, SERVICE_VALIDATE_LINKS, {}, blocking=True, return_response=True
    )
    assert broken["broken"] == 1
    repaired = await hass.services.async_call(
        DOMAIN, SERVICE_REPAIR_LINKS, {}, blocking=True, return_response=True
    )
    assert repaired["repaired"] == 0
    assert repaired["broken"] == 1

    aioclient_mock.clear_requests()
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    repaired = await hass.services.async_call(
        DOMAIN, SERVICE_REPAIR_LINKS, {}, blocking=True, return_response=True
    )
    assert repaired["repaired"] == 1


async def test_add_to_todo(hass) -> None:
    added: list[str] = []

    async def get_items(call):
        return {"todo.test": {"items": [{"summary": "1 Ei"}]}}

    async def add_item(call):
        added.append(call.data["item"])

    hass.services.async_register(
        "todo", "get_items", get_items, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register("todo", "add_item", add_item)
    entry = await setup_entry(
        hass, options={CONF_TODO_ENTITY: "todo.test"}
    )
    entry.runtime_data.store.upsert(_record())
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_ADD_TO_TODO,
        {"recipes": ["Test Recipe"]},
        blocking=True,
        return_response=True,
    )
    assert result["added"] == 1
    assert added == ["2 Eier"]

    hass.config_entries.async_update_entry(entry, options={})
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_ADD_TO_TODO,
            {"recipes": ["Test Recipe"], "todo_entity": ""},
            blocking=True,
        )


async def test_sync_weekplan(hass) -> None:
    assert await async_setup_component(
        hass,
        "input_select",
        {"input_select": {"plan": {"name": "Plan", "options": ["old"]}}},
    )
    entry = await setup_entry(
        hass, options={CONF_WEEKPLAN_SELECTS: ["input_select.plan", "input_select.missing"]}
    )
    entry.runtime_data.store.upsert(_record())
    result = await hass.services.async_call(
        DOMAIN, SERVICE_SYNC_WEEKPLAN, {}, blocking=True, return_response=True
    )
    assert result["updated"] == 1
    assert result["errors"] == ["input_select.missing"]
    assert "Test Recipe" in hass.states.get("input_select.plan").attributes["options"]


async def test_backup_services(hass) -> None:
    hass.services.async_register("persistent_notification", "create", lambda call: None)
    entry = await setup_entry(hass)
    entry.runtime_data.store.upsert(_record())
    created = await hass.services.async_call(
        DOMAIN, SERVICE_CREATE_BACKUP, {}, blocking=True, return_response=True
    )
    assert created["filename"].endswith(".json")
    assert created["url"].startswith("/api/cookit_recipes/backup/")

    await entry.runtime_data.async_remove_recipe(SOURCE_ID)
    restored = await hass.services.async_call(
        DOMAIN,
        SERVICE_RESTORE_BACKUP,
        {"file": created["filename"]},
        blocking=True,
        return_response=True,
    )
    assert restored["created"] == 1
    assert SOURCE_ID in entry.runtime_data.data.recipes

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_RESTORE_BACKUP,
            {"file": "../bad.json"},
            blocking=True,
        )
