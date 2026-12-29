"""Client for the public Home Connect recipe catalog (discover web app).

The official Home Connect app browses its recipe catalog with an anonymous
token issued for the app's public client id.  This module uses the same
public, read-only endpoints to import catalog recipes into the local library.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Final

import aiohttp

from .const import (
    CATALOG_BASE_URL,
    CATALOG_CLIENT_ID,
    CATALOG_LANGUAGE,
    CATALOG_MEDIA_TYPE,
    CATALOG_WEBAPP_URL,
    DOMAIN,
    REQUEST_TIMEOUT,
    SOURCE_ID_PATTERN,
)
from .models import RecipeRecord, RecipeStep

_LOGGER = logging.getLogger(__name__)

TOKEN_EXPIRY_MARGIN: Final = 300.0
MAX_STEPS: Final = 100
MAX_INGREDIENTS: Final = 300


class CatalogError(Exception):
    """Base class for catalog errors."""


class CatalogFetchError(CatalogError):
    """The catalog could not be reached or returned an error."""


class CatalogParseError(CatalogError):
    """The catalog response does not contain the expected fields."""


def _data_store(hass: Any) -> dict[str, Any]:
    store = hass.data.setdefault(DOMAIN, {})
    if not isinstance(store, dict):
        store = {}
        hass.data[DOMAIN] = store
    return store


def _catalog_state(hass: Any) -> dict[str, Any]:
    store = _data_store(hass)
    state = store.setdefault("_catalog", {})
    if not isinstance(state, dict):
        state = {}
        store["_catalog"] = state
    return state


async def async_catalog_token(hass: Any, session: aiohttp.ClientSession) -> str:
    """Return a cached anonymous catalog token, refreshing it when needed."""
    state = _catalog_state(hass)
    token = state.get("token")
    expires_at = state.get("expires_at", 0.0)
    if isinstance(token, str) and token and time.monotonic() < float(expires_at):
        return token

    instance_id = state.get("instance_id")
    if not isinstance(instance_id, str) or not instance_id:
        instance_id = str(uuid.uuid4())
        state["instance_id"] = instance_id

    url = f"{CATALOG_BASE_URL}/account/anonymous"
    headers = {
        "Content-Type": CATALOG_MEDIA_TYPE,
        "Accept": CATALOG_MEDIA_TYPE,
    }
    body = {"clientId": CATALOG_CLIENT_ID, "instanceId": instance_id}
    try:
        async with session.post(
            url,
            json=body,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
        ) as response:
            if response.status != 200:
                raise CatalogFetchError(f"token request failed: HTTP {response.status}")
            payload = await response.json(content_type=None)
    except CatalogError:
        raise
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise CatalogFetchError("token request failed") from err

    data = payload.get("data") if isinstance(payload, dict) else None
    token_data = data.get("tokenData") if isinstance(data, dict) else None
    access_token = token_data.get("access_token") if isinstance(token_data, dict) else None
    if not isinstance(access_token, str) or not access_token:
        raise CatalogParseError("token response has no access_token")
    try:
        expires_in = float(token_data.get("expires_in") or 3600)
    except (TypeError, ValueError):
        expires_in = 3600.0
    state["token"] = access_token
    state["expires_at"] = time.monotonic() + max(60.0, expires_in - TOKEN_EXPIRY_MARGIN)
    return access_token


def _catalog_headers(token: str, language: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Accept-Language": language,
    }


async def _catalog_get(
    hass: Any,
    session: aiohttp.ClientSession,
    path: str,
    *,
    language: str | None = None,
) -> dict[str, Any]:
    lang = language or hass.config.language or CATALOG_LANGUAGE
    token = await async_catalog_token(hass, session)
    url = f"{CATALOG_WEBAPP_URL}{path}"
    try:
        async with session.get(
            url,
            headers=_catalog_headers(token, lang),
            timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
        ) as response:
            if response.status == 401:
                _catalog_state(hass).pop("token", None)
                token = await async_catalog_token(hass, session)
                async with session.get(
                    url,
                    headers=_catalog_headers(token, lang),
                    timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
                ) as retry:
                    if retry.status != 200:
                        raise CatalogFetchError(f"catalog request failed: HTTP {retry.status}")
                    payload = await retry.json(content_type=None)
            elif response.status != 200:
                raise CatalogFetchError(f"catalog request failed: HTTP {response.status}")
            else:
                payload = await response.json(content_type=None)
    except CatalogError:
        raise
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise CatalogFetchError("catalog request failed") from err
    if not isinstance(payload, dict):
        raise CatalogParseError("catalog response is not an object")
    return payload


def _clean_text(value: Any, limit: int = 2000) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:limit]


def _ingredient_text(item: Any) -> str:
    if isinstance(item, str):
        return _clean_text(item, 300)
    if not isinstance(item, dict):
        return ""
    display = item.get("displayText")
    if isinstance(display, str) and display.strip():
        text = display.replace("; ", " ", 1).strip()
        return _clean_text(text, 300)
    amount = _clean_text(item.get("amount"), 40)
    description = _clean_text(item.get("description"), 200)
    return _clean_text(f"{amount} {description}".strip(), 300)


def _iter_ingredients(variant: dict[str, Any]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    lists = variant.get("ingredientLists")
    if not isinstance(lists, list):
        return result
    for ingredient_list in lists:
        if not isinstance(ingredient_list, dict):
            continue
        ingredients = ingredient_list.get("ingredients")
        if not isinstance(ingredients, list):
            continue
        for item in ingredients:
            text = _ingredient_text(item)
            if not text:
                continue
            key = text.casefold()
            if key in seen:
                continue
            seen.add(key)
            result.append(text)
            if len(result) >= MAX_INGREDIENTS:
                return result
    return result


def _extract_steps(variant: dict[str, Any]) -> tuple[RecipeStep, ...]:
    steps_raw = variant.get("steps")
    if not isinstance(steps_raw, list):
        return ()
    steps: list[RecipeStep] = []
    for item in steps_raw:
        if not isinstance(item, dict):
            continue
        title = _clean_text(item.get("title"), 300)
        description = _clean_text(item.get("description"), 4000)
        if not title and not description:
            continue
        settings: list[str] = []
        raw_settings = item.get("settings")
        if isinstance(raw_settings, list):
            for setting in raw_settings:
                if isinstance(setting, dict):
                    text = _clean_text(
                        setting.get("displayText")
                        or setting.get("text")
                        or setting.get("name")
                        or "",
                        300,
                    )
                    if text:
                        settings.append(text)
                elif isinstance(setting, str):
                    text = _clean_text(setting, 300)
                    if text:
                        settings.append(text)
        alternative = item.get("alternativeSetting")
        alternative_text = ""
        if isinstance(alternative, dict):
            alternative_text = _clean_text(alternative.get("text"), 4000)
        steps.append(
            RecipeStep(
                title=title,
                description=description,
                settings=tuple(settings),
                alternative=alternative_text,
            )
        )
        if len(steps) >= MAX_STEPS:
            break
    return tuple(steps)


def _nutrition(variant: dict[str, Any]) -> dict[str, Any]:
    raw = variant.get("nutritionalValues")
    if not isinstance(raw, dict):
        return {}
    result: dict[str, Any] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or len(key) > 60:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            continue
        if isinstance(value, str):
            result[key] = _clean_text(value, 100)
        else:
            result[key] = value
    return result


def _servings(basics: dict[str, Any]) -> tuple[int, str]:
    details = basics.get("servingDetails")
    unit = ""
    amount: Any = None
    if isinstance(details, dict):
        unit = _clean_text(details.get("unit"), 40)
        amount = details.get("amount")
    if not isinstance(amount, (int, float)) or isinstance(amount, bool):
        amount = basics.get("numberOfServings")
    try:
        servings = round(float(amount)) if amount is not None else 4
    except (TypeError, ValueError):
        servings = 4
    if servings <= 0:
        servings = 4
    return servings, unit or "Portionen"


def _minutes(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value <= 0:
        return None
    return max(1, round(float(value) / 60.0))


def _select_variant(
    variants: Any, variant_id: str | None
) -> dict[str, Any]:
    if not isinstance(variants, list) or not variants:
        raise CatalogParseError("recipe has no variants")
    usable = [item for item in variants if isinstance(item, dict) and item.get("id")]
    if not usable:
        raise CatalogParseError("recipe has no usable variant")
    if variant_id:
        for item in usable:
            if str(item.get("id")) == variant_id:
                return item
        raise CatalogParseError("requested variant not found")
    for item in usable:
        basics = item.get("basics")
        if isinstance(basics, dict) and basics:
            return item
    return usable[0]


def record_from_catalog_payload(
    payload: dict[str, Any], variant_id: str | None = None
) -> RecipeRecord:
    """Build a library record from a catalog recipe-details response."""
    recipe = payload.get("recipe")
    if not isinstance(recipe, dict):
        raise CatalogParseError("response has no recipe object")
    source_id = recipe.get("id")
    title = _clean_text(recipe.get("title"), 300)
    if not isinstance(source_id, str) or not SOURCE_ID_PATTERN.fullmatch(source_id):
        raise CatalogParseError("recipe id is not a UUID")
    if not title:
        raise CatalogParseError("recipe has no title")

    variant = _select_variant(payload.get("variants"), variant_id)
    resolved_variant_id = str(variant.get("id"))
    basics = variant.get("basics") if isinstance(variant.get("basics"), dict) else {}
    ingredients = _iter_ingredients(variant)
    image = recipe.get("previewImage")
    servings, servings_type = _servings(basics)
    locale = payload.get("locale")
    return RecipeRecord(
        source_id=source_id,
        name=title,
        ingredients=tuple(ingredients),
        servings=servings,
        servings_type=servings_type,
        prep_minutes=_minutes(basics.get("preparationTime")),
        total_minutes=_minutes(basics.get("totalTime")),
        language=_clean_text(locale, 10) if isinstance(locale, str) else None,
        image=image if isinstance(image, str) and image.startswith("https://") else None,
        variants={"cookit": resolved_variant_id},
        steps=_extract_steps(variant),
        nutrition=_nutrition(variant),
        source="catalog",
    )


async def async_fetch_catalog_recipe(
    hass: Any,
    session: aiohttp.ClientSession,
    source_id: str,
    variant_id: str | None = None,
) -> RecipeRecord:
    """Fetch a recipe from the public catalog and map it to a library record."""
    source_id = source_id.strip()
    if not SOURCE_ID_PATTERN.fullmatch(source_id):
        raise CatalogParseError("source_id is not a UUID")
    payload = await _catalog_get(
        hass, session, f"/api/recipe-details/{source_id}"
    )
    return record_from_catalog_payload(payload, variant_id)
