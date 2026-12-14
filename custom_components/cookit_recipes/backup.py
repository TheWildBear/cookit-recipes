"""Backup and restore helpers for Cookit Recipes."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from aiohttp import web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.util import dt as dt_util

from .const import VERSION
from .coordinator import CookitRecipesCoordinator

_LOGGER = logging.getLogger(__name__)
BACKUP_KEEP = 20


def _backup_dir(hass: HomeAssistant) -> Path:
    return Path(hass.config.path("cookit", "backups"))


async def async_create_backup(
    hass: HomeAssistant, coordinator: CookitRecipesCoordinator
) -> dict[str, Any]:
    """Write a timestamped JSON backup and return its metadata."""
    folder = _backup_dir(hass)
    await hass.async_add_executor_job(folder.mkdir, 0o755, True, True)
    stamp = dt_util.utcnow().strftime("%Y%m%d-%H%M%S")
    filename = f"cookit-recipes-{stamp}.json"
    path = folder / filename
    data = coordinator.export()
    data["created_at"] = dt_util.utcnow().isoformat()
    data["integration_version"] = VERSION
    payload = json.dumps(data, ensure_ascii=False, indent=1)
    await hass.async_add_executor_job(path.write_text, payload, "utf-8")
    await _async_prune(hass, folder)
    return {
        "filename": filename,
        "path": str(path),
        "url": f"/api/cookit_recipes/backup/{filename}",
    }


async def async_list_backups(hass: HomeAssistant) -> list[str]:
    """List backup files, newest first."""
    folder = _backup_dir(hass)
    if not await hass.async_add_executor_job(folder.exists):
        return []
    files = await hass.async_add_executor_job(lambda: list(folder.glob("cookit-recipes-*.json")))
    return sorted((item.name for item in files), reverse=True)


async def async_restore_backup(
    hass: HomeAssistant,
    coordinator: CookitRecipesCoordinator,
    filename: str,
    *,
    replace: bool = False,
) -> dict[str, Any]:
    """Restore a backup file, optionally replacing the library."""
    if Path(filename).name != filename or not filename.endswith(".json"):
        raise ValueError("invalid backup filename")
    path = _backup_dir(hass) / filename
    if not await hass.async_add_executor_job(path.exists):
        raise FileNotFoundError(filename)
    raw = await hass.async_add_executor_job(path.read_text, "utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("backup is not an object")
    pre_backup = None
    if replace:
        pre_backup = await async_create_backup(hass, coordinator)
        created, updated = coordinator.store.replace_from_export(data)
    else:
        created, updated = coordinator.store.import_export(data)
    await coordinator.async_save()
    return {
        "created": created,
        "updated": updated,
        "replace": replace,
        "pre_backup": pre_backup["filename"] if pre_backup else None,
    }


async def _async_prune(hass: HomeAssistant, folder: Path) -> None:
    files = await hass.async_add_executor_job(lambda: list(folder.glob("cookit-recipes-*.json")))
    files.sort(key=lambda item: item.name, reverse=True)
    for old in files[BACKUP_KEEP:]:
        await hass.async_add_executor_job(old.unlink)


class BackupDownloadView(HomeAssistantView):
    """Admin-only download endpoint for backups."""

    url = "/api/cookit_recipes/backup/{filename}"
    name = "api:cookit_recipes:backup"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, filename: str) -> web.StreamResponse:
        user = request.get("hass_user")
        if user is None or not getattr(user, "is_admin", False):
            return web.Response(status=403)
        if Path(filename).name != filename or not filename.endswith(".json"):
            return web.Response(status=404)
        path = _backup_dir(self.hass) / filename
        if not await self.hass.async_add_executor_job(path.exists):
            return web.Response(status=404)
        body = await self.hass.async_add_executor_job(path.read_bytes)
        return web.Response(
            body=body,
            content_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
