"""Tests for the 0.3.0 options flow (browser, backup, settings)."""

from __future__ import annotations

from custom_components.cookit_recipes.backup import _backup_dir, async_create_backup
from custom_components.cookit_recipes.const import (
    CONF_CAPTURE_DELAY,
    CONF_EXCLUDE_GARNISHES,
    CONF_REMINDER_BATCH,
    CONF_TODO_ENTITY,
    CONF_WEEKPLAN_SELECTS,
)
from custom_components.cookit_recipes.models import RecipeRecord
from homeassistant.data_entry_flow import FlowResultType

from tests.helpers import SHARE_URL, SOURCE_ID, make_share_html, setup_entry

SECOND_ID = "57247780-7e25-43d1-aff9-12674ea15c2d"


def _record(source=SOURCE_ID, name="Alpha", **kwargs):
    values = {
        "source_id": source,
        "name": name,
        "ingredients": ("1 Ei",),
        "share_url": SHARE_URL,
        "app_link": "https://qr.home-connect.com/?x",
    }
    values.update(kwargs)
    return RecipeRecord(**values)


async def _menu(hass, entry, option):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    return await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": option}
    )


async def test_options_settings_new_fields(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-030")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_CAPTURE_DELAY: 12,
            CONF_EXCLUDE_GARNISHES: True,
            CONF_TODO_ENTITY: "todo.test",
            CONF_REMINDER_BATCH: "20",
            CONF_WEEKPLAN_SELECTS: ["input_select.a", "input_select.b"],
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_CAPTURE_DELAY] == 12
    assert result["data"][CONF_EXCLUDE_GARNISHES] is True
    assert result["data"][CONF_TODO_ENTITY] == "todo.test"
    assert result["data"][CONF_REMINDER_BATCH] == 20
    assert result["data"][CONF_WEEKPLAN_SELECTS] == [
        "input_select.a",
        "input_select.b",
    ]


async def test_options_manage_flow(hass, aioclient_mock) -> None:
    hass.services.async_register(
        "persistent_notification", "create", lambda call: None
    )
    entry = await setup_entry(hass, entry_id="options-manage")
    entry.runtime_data.store.upsert(_record())
    entry.runtime_data.store.upsert(_record(SECOND_ID, "Beta"))

    result = await _menu(hass, entry, "manage_recipes")
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"query": "Alpha"}
    )
    assert result["step_id"] == "manage_results"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Alpha"}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "manage_detail"
    assert result["description_placeholders"]["name"] == "Alpha"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_app"}
    )
    assert result["step_id"] == "manage_detail"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_meta"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"favorite": True, "category": "Hauptgericht", "tags": "schnell, vegetarisch"},
    )
    assert result["step_id"] == "manage_detail"
    assert entry.runtime_data.store.recipes[SOURCE_ID].favorite is True

    aioclient_mock.get(SHARE_URL, text=make_share_html(name="Alpha"))
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_refresh"}
    )
    assert result["step_id"] == "manage_detail"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_back"}
    )
    assert result["step_id"] == "manage_recipes"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"query": ""}
    )
    assert result["step_id"] == "manage_results"


async def test_options_manage_no_matches_and_not_loaded(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-manage-no-match")
    entry.runtime_data.store.upsert(_record())
    result = await _menu(hass, entry, "manage_recipes")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"query": "nothing"}
    )
    assert result["errors"] == {"base": "no_matches"}

    loaded = await setup_entry(hass, entry_id="options-manage-not-loaded")
    loaded.runtime_data = None
    result = await hass.config_entries.options.async_init(loaded.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_recipes"}
    )
    assert result["type"] is FlowResultType.ABORT


async def test_options_manage_remove(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-manage-remove")
    entry.runtime_data.store.upsert(_record())
    result = await _menu(hass, entry, "manage_recipes")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"query": "Alpha"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Alpha"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_remove"}
    )
    assert result["step_id"] == "remove_recipe_confirm"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm": True}
    )
    assert result["step_id"] == "remove_done"
    assert entry.runtime_data.store.recipes == {}


async def test_options_backup_flow(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-backup")
    entry.runtime_data.store.upsert(_record())
    created = await async_create_backup(hass, entry.runtime_data)

    result = await _menu(hass, entry, "backup")
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "backup_create"}
    )
    assert result["step_id"] == "backup_done"
    assert "cookit-recipes-" in result["description_placeholders"]["path"]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "backup"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "backup_restore"}
    )
    assert result["step_id"] == "backup_restore"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"file": created["filename"], "replace": True}
    )
    assert result["step_id"] == "backup_restored"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_options_backup_no_files(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-backup-none")
    folder = _backup_dir(hass)
    await hass.async_add_executor_job(folder.mkdir, 0o755, True, True)
    for old in await hass.async_add_executor_job(
        lambda: list(folder.glob("cookit-recipes-*.json"))
    ):
        await hass.async_add_executor_job(old.unlink)
    result = await _menu(hass, entry, "backup")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "backup_restore"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_backups"


async def test_options_backup_invalid_file(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-backup-invalid")
    folder = _backup_dir(hass)
    await hass.async_add_executor_job(folder.mkdir, 0o755, True, True)
    bad = folder / "cookit-recipes-bad.json"
    await hass.async_add_executor_job(bad.write_text, "{}", "utf-8")
    result = await _menu(hass, entry, "backup")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "backup_restore"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"file": bad.name, "replace": False}
    )
    assert result["errors"] == {"base": "invalid_backup"}


async def test_options_manage_abort_branches(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-manage-aborts")
    entry.runtime_data.store.upsert(_record())
    result = await _menu(hass, entry, "manage_recipes")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"query": "Alpha"}
    )
    await entry.runtime_data.async_remove_recipe(SOURCE_ID)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Alpha"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unknown_recipe"

    # Not loaded abort branches


async def test_options_manage_refresh_paths(hass, aioclient_mock) -> None:
    hass.services.async_register(
        "persistent_notification", "create", lambda call: None
    )
    entry = await setup_entry(hass, entry_id="options-manage-refresh")
    entry.runtime_data.store.upsert(_record(share_url=""))
    result = await _menu(hass, entry, "manage_recipes")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"query": "Alpha"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Alpha"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_refresh"}
    )
    assert result["step_id"] == "manage_detail"

    entry.runtime_data.store.recipes[SOURCE_ID].share_url = SHARE_URL
    aioclient_mock.get(SHARE_URL, status=500)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "manage_refresh"}
    )
    assert result["step_id"] == "manage_detail"


async def test_options_backup_not_loaded(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-backup-not-loaded")
    entry.runtime_data = None
    result = await _menu(hass, entry, "backup")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "backup_create"}
    )
    assert result["reason"] == "not_loaded"
    result = await _menu(hass, entry, "backup")
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "backup_restore"}
    )
    assert result["reason"] == "not_loaded"
