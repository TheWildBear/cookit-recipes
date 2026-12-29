"""Data models for the Cookit Recipes integration."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Self


def _require_str(data: Mapping[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str):
        raise TypeError(f"{key} must be a string")
    return value


def _optional_str(data: Mapping[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{key} must be a string or null")
    return value


def _optional_int(data: Mapping[str, Any], key: str) -> int | None:
    value = data.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{key} must be an integer or null")
    return value


def _str_tuple(data: Mapping[str, Any], key: str) -> tuple[str, ...]:
    value = data.get(key)
    if not isinstance(value, (list, tuple)):
        raise TypeError(f"{key} must be a list")
    if not all(isinstance(item, str) for item in value):
        raise TypeError(f"{key} must only contain strings")
    return tuple(value)


def _optional_bool(data: Mapping[str, Any], key: str) -> bool:
    value = data.get(key)
    if isinstance(value, bool):
        return value
    return False


def _variant_map(value: Any) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise TypeError("variants must be an object")
    result: dict[str, str] = {}
    for appliance, variant in value.items():
        if not isinstance(appliance, str) or not isinstance(variant, str):
            raise TypeError("variants must map strings to strings")
        if variant:
            result[appliance] = variant
    return result



@dataclass(slots=True)
class RecipeStep:
    """A single preparation step from the recipe catalog."""

    title: str = ""
    description: str = ""
    settings: tuple[str, ...] = ()
    alternative: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize the step."""
        return {
            "title": self.title,
            "description": self.description,
            "settings": list(self.settings),
            "alternative": self.alternative,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Self:
        """Create a step from stored data."""
        if not isinstance(data, Mapping):
            raise TypeError("step must be an object")
        title = _optional_str(data, "title") or ""
        description = _optional_str(data, "description") or ""
        alternative = _optional_str(data, "alternative") or ""
        settings_raw = data.get("settings")
        if settings_raw is None:
            settings: tuple[str, ...] = ()
        elif isinstance(settings_raw, (list, tuple)) and all(
            isinstance(item, str) for item in settings_raw
        ):
            settings = tuple(settings_raw)
        else:
            raise TypeError("step settings must be a list of strings")
        if len(title) > 300 or len(description) > 8000 or len(alternative) > 8000:
            raise ValueError("step text is too long")
        if len(settings) > 50 or any(len(item) > 500 for item in settings):
            raise ValueError("too many step settings")
        return cls(
            title=title,
            description=description,
            settings=settings,
            alternative=alternative,
        )


def _steps(value: Any) -> tuple[RecipeStep, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)):
        raise TypeError("steps must be a list")
    if len(value) > 100:
        raise ValueError("too many steps")
    return tuple(RecipeStep.from_dict(item) for item in value)


def _nutrition(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise TypeError("nutrition must be an object")
    if len(value) > 40:
        raise ValueError("too many nutrition values")
    result: dict[str, Any] = {}
    for key, item in value.items():
        if not isinstance(key, str) or len(key) > 60:
            raise TypeError("nutrition keys must be short strings")
        if isinstance(item, bool) or not isinstance(item, (int, float, str)):
            raise TypeError("nutrition values must be numbers or strings")
        if isinstance(item, str) and len(item) > 100:
            raise ValueError("nutrition text is too long")
        result[key] = item
    return result


@dataclass(slots=True)
class RecipeRecord:
    """A recipe stored by the integration."""

    source_id: str
    name: str
    ingredients: tuple[str, ...]
    servings: int = 4
    servings_type: str = "Portionen"
    prep_minutes: int | None = None
    total_minutes: int | None = None
    share_code: str = ""
    share_url: str = ""
    app_link: str = ""
    language: str | None = None
    image: str | None = None
    variants: dict[str, str] = field(default_factory=dict)
    favorite: bool = False
    tags: tuple[str, ...] = ()
    category: str = ""
    last_cooked_at: str = ""
    cook_count: int = 0
    variant_reminder_at: str = ""
    imported_at: str = ""
    updated_at: str = ""
    steps: tuple[RecipeStep, ...] = ()
    nutrition: dict[str, Any] = field(default_factory=dict)
    source: str = "share"

    def to_dict(self) -> dict[str, Any]:
        """Serialize the record for the store and service responses."""
        return {
            "source_id": self.source_id,
            "name": self.name,
            "ingredients": list(self.ingredients),
            "servings": self.servings,
            "servings_type": self.servings_type,
            "prep_minutes": self.prep_minutes,
            "total_minutes": self.total_minutes,
            "share_code": self.share_code,
            "share_url": self.share_url,
            "app_link": self.app_link,
            "language": self.language,
            "image": self.image,
            "variants": dict(self.variants),
            "favorite": self.favorite,
            "tags": list(self.tags),
            "category": self.category,
            "last_cooked_at": self.last_cooked_at,
            "cook_count": self.cook_count,
            "variant_reminder_at": self.variant_reminder_at,
            "imported_at": self.imported_at,
            "updated_at": self.updated_at,
            "steps": [step.to_dict() for step in self.steps],
            "nutrition": dict(self.nutrition),
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Self:
        """Create a record from stored data."""
        source_id = _require_str(data, "source_id")
        name = _require_str(data, "name")
        if not source_id or not name.strip():
            raise ValueError("source_id and name must not be empty")
        servings = _optional_int(data, "servings")
        return cls(
            source_id=source_id,
            name=name.strip(),
            ingredients=_str_tuple(data, "ingredients"),
            servings=servings if servings is not None else 4,
            servings_type=_optional_str(data, "servings_type") or "Portionen",
            prep_minutes=_optional_int(data, "prep_minutes"),
            total_minutes=_optional_int(data, "total_minutes"),
            share_code=_optional_str(data, "share_code") or "",
            share_url=_optional_str(data, "share_url") or "",
            app_link=_optional_str(data, "app_link") or "",
            language=_optional_str(data, "language"),
            image=_optional_str(data, "image"),
            variants=_variant_map(data.get("variants")),
            favorite=_optional_bool(data, "favorite"),
            tags=_str_tuple(data, "tags") if data.get("tags") is not None else (),
            category=_optional_str(data, "category") or "",
            last_cooked_at=_optional_str(data, "last_cooked_at") or "",
            cook_count=_optional_int(data, "cook_count") or 0,
            variant_reminder_at=_optional_str(data, "variant_reminder_at") or "",
            imported_at=_optional_str(data, "imported_at") or "",
            updated_at=_optional_str(data, "updated_at") or "",
            steps=_steps(data.get("steps")),
            nutrition=_nutrition(data.get("nutrition")),
            source=_optional_str(data, "source") or "share",
        )


@dataclass(slots=True)
class Detection:
    """The last recipe reported by the appliance or an automation."""

    source_id: str
    variant_id: str
    appliance: str
    name: str | None = None
    detected_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize the detection."""
        return {
            "source_id": self.source_id,
            "variant_id": self.variant_id,
            "appliance": self.appliance,
            "name": self.name,
            "detected_at": self.detected_at,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Self:
        """Create a detection from stored data."""
        return cls(
            source_id=_require_str(data, "source_id"),
            variant_id=_require_str(data, "variant_id"),
            appliance=_require_str(data, "appliance"),
            name=_optional_str(data, "name"),
            detected_at=_optional_str(data, "detected_at") or "",
        )


@dataclass(slots=True)
class CookitRecipesSnapshot:
    """Immutable-ish view of the integration data for entities."""

    recipes: dict[str, RecipeRecord]
    pending_variants: dict[str, dict[str, str]]
    last_import: str | None
    last_detected: Detection | None
