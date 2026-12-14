"""Persistent recipe store with legacy import support."""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import build_app_link
from .const import (
    CAPTURE_COOLDOWN_HOURS,
    DEFAULT_APPLIANCE,
    STORAGE_KEY,
    STORAGE_VERSION,
)
from .models import CookitRecipesSnapshot, Detection, RecipeRecord

_LOGGER = logging.getLogger(__name__)


class StoreError(Exception):
    """Raised when the stored data cannot be read."""


class RecipeStore:
    """Read, mutate and persist the recipe library."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._recipes: dict[str, RecipeRecord] = {}
        self._pending_variants: dict[str, dict[str, str]] = {}
        self._last_import: str | None = None
        self._last_detected: Detection | None = None
        self._notified_sources: dict[str, str] = {}

    async def async_load(self) -> None:
        """Load the store from disk."""
        stored = await self._store.async_load()
        if stored is None:
            return
        if not isinstance(stored, dict):
            raise StoreError("store data is not an object")

        recipes = stored.get("recipes")
        if recipes is not None and not isinstance(recipes, dict):
            raise StoreError("recipes is not an object")
        for key, raw in (recipes or {}).items():
            if not isinstance(key, str) or not isinstance(raw, dict):
                _LOGGER.warning("Skipping malformed recipe entry %r", key)
                continue
            try:
                record = RecipeRecord.from_dict(raw)
            except (TypeError, ValueError) as err:
                _LOGGER.warning("Skipping invalid recipe entry %r: %s", key, err)
                continue
            self._recipes[key] = record

        pending = stored.get("pending_variants")
        if pending is not None and not isinstance(pending, dict):
            raise StoreError("pending_variants is not an object")
        for source_id, variants in (pending or {}).items():
            if not isinstance(source_id, str) or not isinstance(variants, dict):
                continue
            clean = {
                str(appliance): str(variant)
                for appliance, variant in variants.items()
                if isinstance(appliance, str) and isinstance(variant, str) and variant
            }
            if clean:
                self._pending_variants[source_id] = clean

        self._load_notified_sources(stored)
        last_import = stored.get("last_import")
        self._last_import = last_import if isinstance(last_import, str) else None

        detected = stored.get("last_detected")
        if isinstance(detected, dict):
            try:
                self._last_detected = Detection.from_dict(detected)
            except (TypeError, ValueError):
                self._last_detected = None

    def _load_notified_sources(self, stored: Mapping[str, Any]) -> None:
        notified = stored.get("notified_sources")
        if not isinstance(notified, dict):
            return
        self._notified_sources = {
            str(source): str(timestamp)
            for source, timestamp in notified.items()
            if isinstance(source, str) and isinstance(timestamp, str)
        }

    async def async_save(self) -> None:
        """Persist the current data."""
        await self._store.async_save(self._as_dict())

    def snapshot(self) -> CookitRecipesSnapshot:
        """Return the current state for entities."""
        return CookitRecipesSnapshot(
            recipes=dict(self._recipes),
            pending_variants={key: dict(value) for key, value in self._pending_variants.items()},
            last_import=self._last_import,
            last_detected=self._last_detected,
        )

    @property
    def recipes(self) -> dict[str, RecipeRecord]:
        """Return the recipes keyed by source id."""
        return self._recipes

    @property
    def pending_variants(self) -> dict[str, dict[str, str]]:
        """Return variants that are waiting for their recipe to be imported."""
        return self._pending_variants

    @property
    def last_import(self) -> str | None:
        """Return the last successful import time."""
        return self._last_import

    def resolve(self, name: str | None = None, source_id: str | None = None) -> RecipeRecord | None:
        """Find a recipe by source id or (case-insensitive) name."""
        if source_id:
            return self._recipes.get(source_id)
        if not name:
            return None
        wanted = name.strip().casefold()
        for record in sorted(self._recipes.values(), key=lambda item: item.name.casefold()):
            if record.name.casefold() == wanted:
                return record
        return None

    def upsert(self, record: RecipeRecord) -> tuple[bool, bool]:
        """Insert or update a recipe. Returns (created, updated)."""
        now = dt_util.utcnow().isoformat()
        existing = self._recipes.get(record.source_id)
        if existing is not None:
            record.imported_at = existing.imported_at or now
            record.updated_at = now
            record.variant_reminder_at = existing.variant_reminder_at
            record.favorite = existing.favorite
            record.tags = existing.tags
            record.category = existing.category
            record.last_cooked_at = existing.last_cooked_at
            record.cook_count = existing.cook_count
            self._notified_sources.pop(record.source_id, None)
            if not record.variants:
                record.variants = dict(existing.variants)
            self._recipes[record.source_id] = record
            self._last_import = now
            self._apply_detected_name(record)
            return False, True

        record.imported_at = now
        record.updated_at = now
        pending = self._pending_variants.pop(record.source_id, None)
        if pending:
            record.variants.update(pending)
        self._recipes[record.source_id] = record
        self._last_import = now
        self._notified_sources.pop(record.source_id, None)
        self._apply_detected_name(record)
        return True, False

    def remove(self, source_id: str) -> RecipeRecord | None:
        """Remove a recipe and return it, if it existed."""
        return self._recipes.pop(source_id, None)

    def set_variant(
        self, source_id: str, variant_id: str, appliance: str = DEFAULT_APPLIANCE
    ) -> tuple[bool, str | None]:
        """Attach a variant id to a recipe or remember it as pending."""
        record = self._recipes.get(source_id)
        if record is None:
            self._pending_variants.setdefault(source_id, {})[appliance] = variant_id
            return False, None
        record.variants[appliance] = variant_id
        record.updated_at = dt_util.utcnow().isoformat()
        return True, record.name

    def set_metadata(
        self,
        source_id: str,
        *,
        favorite: bool | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
    ) -> RecipeRecord | None:
        """Update user metadata for a recipe."""
        record = self._recipes.get(source_id)
        if record is None:
            return None
        if favorite is not None:
            record.favorite = favorite
        if category is not None:
            record.category = category
        if tags is not None:
            record.tags = tuple(tag.strip() for tag in tags if tag.strip())
        record.updated_at = dt_util.utcnow().isoformat()
        return record

    def mark_cooked(self, source_id: str) -> RecipeRecord | None:
        """Record a cooked run for a recipe."""
        record = self._recipes.get(source_id)
        if record is None:
            return None
        record.last_cooked_at = dt_util.utcnow().isoformat()
        record.cook_count += 1
        return record

    def should_notify_unknown(self, source_id: str) -> bool:
        """Return True when an unknown source has not been notified recently."""
        last = self._notified_sources.get(source_id)
        if not last:
            return True
        parsed = dt_util.parse_datetime(last)
        if parsed is None:
            return True
        return (dt_util.utcnow() - parsed) >= timedelta(hours=CAPTURE_COOLDOWN_HOURS)

    def mark_unknown_notified(self, source_id: str) -> None:
        """Remember that an unknown source was notified."""
        self._notified_sources[source_id] = dt_util.utcnow().isoformat()

    def set_detection(self, detection: Detection) -> None:
        """Remember the last detected recipe."""
        self._last_detected = detection

    def _apply_detected_name(self, record: RecipeRecord) -> None:
        """Fill in the name of a detection once the recipe is known."""
        if self._last_detected is not None and self._last_detected.source_id == record.source_id:
            self._last_detected.name = record.name

    def import_records(self, records: Iterable[RecipeRecord]) -> tuple[int, int]:
        """Merge a list of complete records. Returns (created, updated)."""
        created = updated = 0
        for record in records:
            was_created, was_updated = self.upsert(record)
            created += int(was_created)
            updated += int(was_updated)
        return created, updated

    def import_legacy(self, data: Mapping[str, Any]) -> tuple[int, int]:
        """Import the legacy recipe book JSON (`rezepte`/`links`/`ids`)."""
        recipes = data.get("rezepte")
        if not isinstance(recipes, dict):
            raise TypeError("legacy data has no rezepte object")
        links = data.get("links") if isinstance(data.get("links"), dict) else {}
        ids = data.get("ids") if isinstance(data.get("ids"), dict) else {}
        now = dt_util.utcnow().isoformat()
        records: list[RecipeRecord] = []

        for name, raw in recipes.items():
            if not isinstance(name, str) or not isinstance(raw, dict):
                continue
            link = links.get(name) if isinstance(links, dict) else None
            id_pair = ids.get(name) if isinstance(ids, dict) else None
            source_id = None
            variant_id = ""
            if isinstance(id_pair, dict):
                source_id = id_pair.get("quelle")
                variant_id = id_pair.get("variante") or ""
            if not isinstance(source_id, str) and isinstance(link, dict):
                source_id = link.get("quelle")
            if not isinstance(source_id, str) or not source_id:
                _LOGGER.warning("Skipping legacy recipe %r without source id", name)
                continue
            raw_ingredients = raw.get("zutaten")
            if not isinstance(raw_ingredients, list):
                _LOGGER.warning("Skipping legacy recipe %r without ingredients", name)
                continue
            ingredients = tuple(
                item.strip() for item in raw_ingredients if isinstance(item, str) and item.strip()
            )
            app_link = link.get("link") if isinstance(link, dict) else None
            variants: dict[str, str] = {}
            if variant_id:
                variants[DEFAULT_APPLIANCE] = variant_id
            records.append(
                RecipeRecord(
                    source_id=source_id,
                    name=name,
                    ingredients=ingredients,
                    servings=_int_or_default(raw.get("portionen"), 4),
                    servings_type=_str_or_default(raw.get("portionsart"), "Portionen"),
                    prep_minutes=_int_or_none(raw.get("zeit_min")),
                    total_minutes=_int_or_none(raw.get("gesamt_min")),
                    share_code="",
                    share_url="",
                    app_link=app_link if isinstance(app_link, str) else build_app_link(source_id),
                    language=None,
                    image=None,
                    variants=variants,
                    imported_at=now,
                    updated_at=now,
                )
            )

        return self.import_records(records)

    def import_export(self, data: Mapping[str, Any]) -> tuple[int, int]:
        """Restore an export object (recipes, pending variants, detection)."""
        raw_records = data.get("recipes")
        if not isinstance(raw_records, list):
            raise TypeError("export data has no recipes list")
        records: list[RecipeRecord] = []
        for item in raw_records:
            if not isinstance(item, dict):
                raise TypeError("recipe record is not an object")
            records.append(RecipeRecord.from_dict(item))
        created, updated = self.import_records(records)
        self._restore_pending(data.get("pending_variants"))
        last_import = data.get("last_import")
        if isinstance(last_import, str):
            self._last_import = last_import
        self._restore_detection(data.get("last_detected"))
        notified = data.get("notified_sources")
        if isinstance(notified, dict):
            self._notified_sources = {
                str(source): str(timestamp)
                for source, timestamp in notified.items()
                if isinstance(source, str) and isinstance(timestamp, str)
            }
        return created, updated

    def _restore_pending(self, pending: Any) -> None:
        """Merge pending variants from an export."""
        if not isinstance(pending, dict):
            return
        for source_id, variants in pending.items():
            if not isinstance(source_id, str) or not isinstance(variants, dict):
                continue
            clean = {
                str(appliance): str(variant)
                for appliance, variant in variants.items()
                if isinstance(appliance, str) and isinstance(variant, str) and variant
            }
            if not clean:
                continue
            record = self._recipes.get(source_id)
            if record is not None:
                record.variants.update(clean)
            else:
                self._pending_variants[source_id] = clean

    def _restore_detection(self, detected: Any) -> None:
        """Restore the last detection from an export."""
        if not isinstance(detected, dict):
            return
        try:
            self._last_detected = Detection.from_dict(detected)
        except (TypeError, ValueError):
            self._last_detected = None
            return
        record = self._recipes.get(self._last_detected.source_id)
        if record is not None:
            self._last_detected.name = record.name

    def replace_from_export(self, data: Mapping[str, Any]) -> tuple[int, int]:
        """Replace the library with an export."""
        self._recipes = {}
        self._pending_variants = {}
        self._last_detected = None
        self._notified_sources = {}
        return self.import_export(data)

    def export(self) -> dict[str, Any]:
        """Export the complete store for backup or migration."""
        return {
            "version": STORAGE_VERSION,
            "recipes": [record.to_dict() for record in self._recipes.values()],
            "pending_variants": {key: dict(value) for key, value in self._pending_variants.items()},
            "last_import": self._last_import,
            "last_detected": self._last_detected.to_dict() if self._last_detected else None,
            "notified_sources": dict(self._notified_sources),
        }

    def _as_dict(self) -> dict[str, Any]:
        return {
            "recipes": {source_id: record.to_dict() for source_id, record in self._recipes.items()},
            "pending_variants": {key: dict(value) for key, value in self._pending_variants.items()},
            "last_import": self._last_import,
            "last_detected": self._last_detected.to_dict() if self._last_detected else None,
            "notified_sources": dict(self._notified_sources),
        }


def _int_or_none(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _int_or_default(value: Any, default: int) -> int:
    parsed = _int_or_none(value)
    return parsed if parsed is not None else default


def _str_or_default(value: Any, default: str) -> str:
    return value if isinstance(value, str) and value else default
