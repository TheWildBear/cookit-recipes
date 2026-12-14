"""Tests for backup, restore and the admin download endpoint."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from custom_components.cookit_recipes.backup import (
    BackupDownloadView,
    _async_prune,
    _backup_dir,
    async_create_backup,
    async_list_backups,
    async_restore_backup,
)
from custom_components.cookit_recipes.models import RecipeRecord

from tests.helpers import SOURCE_ID, setup_entry


class Request:
    def __init__(self, admin: bool = True) -> None:
        self.user = SimpleNamespace(is_admin=admin)

    def get(self, key):
        return self.user if key == "hass_user" else None


async def test_create_list_restore(hass) -> None:
    entry = await setup_entry(hass)
    entry.runtime_data.store.upsert(
        RecipeRecord(
            source_id=SOURCE_ID,
            name="Backup Recipe",
            ingredients=("1 Ei",),
            favorite=True,
            tags=("tag",),
        )
    )
    created = await async_create_backup(hass, entry.runtime_data)
    assert created["filename"].endswith(".json")
    assert created["filename"] in await async_list_backups(hass)

    await entry.runtime_data.async_remove_recipe(SOURCE_ID)
    restored = await async_restore_backup(
        hass, entry.runtime_data, created["filename"], replace=False
    )
    assert restored["created"] == 1
    assert entry.runtime_data.store.recipes[SOURCE_ID].favorite is True
    assert entry.runtime_data.store.recipes[SOURCE_ID].tags == ("tag",)

    replaced = await async_restore_backup(
        hass, entry.runtime_data, created["filename"], replace=True
    )
    assert replaced["pre_backup"]
    assert replaced["replace"] is True


async def test_restore_invalid(hass) -> None:
    entry = await setup_entry(hass)
    with pytest.raises(ValueError):
        await async_restore_backup(hass, entry.runtime_data, "../bad.json")
    with pytest.raises(FileNotFoundError):
        await async_restore_backup(hass, entry.runtime_data, "missing.json")

    folder = _backup_dir(hass)
    await hass.async_add_executor_job(folder.mkdir, 0o755, True, True)
    bad = folder / "cookit-recipes-bad.json"
    await hass.async_add_executor_job(bad.write_text, "not-json", "utf-8")
    with pytest.raises(ValueError):
        await async_restore_backup(hass, entry.runtime_data, bad.name)


async def test_download_view(hass) -> None:
    entry = await setup_entry(hass)
    created = await async_create_backup(hass, entry.runtime_data)
    view = BackupDownloadView(hass)
    response = await view.get(Request(), created["filename"])
    assert response.status == 200
    assert response.content_type == "application/json"

    denied = await view.get(Request(False), created["filename"])
    assert denied.status == 403
    missing = await view.get(Request(), "missing.json")
    assert missing.status == 404
    traversal = await view.get(Request(), "../x.json")
    assert traversal.status == 404


async def test_prune_and_empty_list(hass, monkeypatch) -> None:
    folder = _backup_dir(hass)
    await hass.async_add_executor_job(folder.mkdir, 0o755, True, True)
    for old in await hass.async_add_executor_job(
        lambda: list(folder.glob("cookit-recipes-*.json"))
    ):
        await hass.async_add_executor_job(old.unlink)
    assert await async_list_backups(hass) == []
    for index in range(3):
        path = folder / f"cookit-recipes-2026010{index}-000000.json"
        await hass.async_add_executor_job(path.write_text, "{}", "utf-8")
    monkeypatch.setattr("custom_components.cookit_recipes.backup.BACKUP_KEEP", 1)
    await _async_prune(hass, folder)
    assert len(await async_list_backups(hass)) == 1
