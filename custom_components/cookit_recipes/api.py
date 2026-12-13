"""HTTP client and HTML/JSON-LD parser for Home Connect recipe share pages."""

from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any, Final
from urllib.parse import parse_qs, urlsplit, urlunsplit

import aiohttp

from .const import (
    MAX_RESPONSE_BYTES,
    REQUEST_TIMEOUT,
    SHARE_CODE_PATTERN,
    SHARE_HOST,
    SOURCE_ID_PATTERN,
)
from .models import RecipeRecord

_LOGGER = logging.getLogger(__name__)

OG_URL_PATTERNS: Final = (
    re.compile(
        r'<meta[^>]+property=["\']og:url["\'][^>]+content=["\']([^"\']+)["\']',
        re.IGNORECASE,
    ),
    re.compile(
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:url["\']',
        re.IGNORECASE,
    ),
)
OG_LOCALE_PATTERNS: Final = (
    re.compile(
        r'<meta[^>]+property=["\']og:locale["\'][^>]+content=["\']([^"\']+)["\']',
        re.IGNORECASE,
    ),
    re.compile(
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:locale["\']',
        re.IGNORECASE,
    ),
)
JSON_LD_PATTERN: Final = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)
DURATION_PATTERN: Final = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?")


class RecipeError(Exception):
    """Base class for recipe errors."""


class InvalidRecipeUrl(RecipeError):
    """The URL is not a public home-connect.recipes share link."""


class RecipeFetchError(RecipeError):
    """The share page could not be fetched."""


class RecipeParseError(RecipeError):
    """The share page does not contain the expected recipe data."""


def parse_share_url(url: str) -> tuple[str, str]:
    """Validate and normalize a share URL. Returns the URL and its share code."""
    parsed = urlsplit(url.strip())
    if parsed.scheme != "https" or parsed.hostname != SHARE_HOST:
        raise InvalidRecipeUrl(url)
    if parsed.username or parsed.password or parsed.port:
        raise InvalidRecipeUrl(url)
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 2:
        raise InvalidRecipeUrl(url)
    code, slug = parts
    if not SHARE_CODE_PATTERN.fullmatch(code) or not slug:
        raise InvalidRecipeUrl(url)
    normalized = urlunsplit(("https", SHARE_HOST, f"/{code}/{slug}", "", ""))
    return normalized, code


def build_app_link(source_id: str) -> str:
    """Build the Home Connect app deep link for a recipe source id."""
    payload = f"homeconnect://openRecipe?sourceId={source_id}&shared"
    return "https://qr.home-connect.com/?" + base64.b64encode(payload.encode()).decode()


def _first_match(patterns: tuple[re.Pattern[str], ...], html: str) -> str | None:
    for pattern in patterns:
        match = pattern.search(html)
        if match:
            return match.group(1)
    return None


def _source_id_from_og_url(og_url: str) -> str:
    query = urlsplit(og_url).query
    if not query:
        raise RecipeParseError("og:url has no payload")
    try:
        decoded = base64.b64decode(query + "=" * (-len(query) % 4)).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as err:
        raise RecipeParseError("og:url payload is not base64") from err
    payload = urlsplit(decoded)
    if payload.scheme != "homeconnect" or payload.netloc != "openRecipe":
        raise RecipeParseError("og:url payload is not an openRecipe link")
    source_ids = parse_qs(payload.query).get("sourceId")
    if not source_ids:
        raise RecipeParseError("og:url payload has no sourceId")
    source_id = source_ids[0]
    if not SOURCE_ID_PATTERN.fullmatch(source_id):
        raise RecipeParseError("sourceId is not a UUID")
    return source_id


def _recipe_json(html: str) -> dict[str, Any]:
    for match in JSON_LD_PATTERN.finditer(html):
        try:
            payload: Any = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        candidates = payload if isinstance(payload, list) else [payload]
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            recipe_type = candidate.get("@type")
            if recipe_type == "Recipe" or (
                isinstance(recipe_type, list) and "Recipe" in recipe_type
            ):
                return candidate
    raise RecipeParseError("no JSON-LD Recipe block found")


def minutes_from_duration(value: str | None) -> int | None:
    """Parse an ISO 8601 duration as used by schema.org (days/hours/minutes/seconds)."""
    if not value:
        return None
    match = DURATION_PATTERN.fullmatch(value)
    if not match:
        return None
    days, hours, minutes, seconds = (int(part) if part else 0 for part in match.groups())
    return days * 1440 + hours * 60 + minutes + (1 if seconds >= 30 else 0)


def _servings(value: str) -> tuple[int, str]:
    match = re.match(r"\s*(\d+)", value)
    servings = int(match.group(1)) if match else 4
    if "Portion" in value:
        servings_type = "Portionen"
    elif value.strip():
        servings_type = value.strip().split(" ")[-1]
    else:
        servings_type = "Portionen"
    return servings, servings_type


def parse_share_page(html: str, url: str) -> RecipeRecord:
    """Parse a fetched share page into a recipe record."""
    normalized, code = parse_share_url(url)
    og_url = _first_match(OG_URL_PATTERNS, html)
    if og_url is None:
        raise RecipeParseError("no og:url meta tag")
    source_id = _source_id_from_og_url(og_url)
    recipe = _recipe_json(html)

    name = recipe.get("name")
    if not isinstance(name, str) or not name.strip():
        raise RecipeParseError("recipe has no name")
    raw_ingredients = recipe.get("recipeIngredient")
    if not isinstance(raw_ingredients, list):
        raise RecipeParseError("recipe has no ingredient list")
    ingredients = tuple(
        item.strip() for item in raw_ingredients if isinstance(item, str) and item.strip()
    )
    if not ingredients:
        raise RecipeParseError("recipe has no ingredients")
    yield_raw = recipe.get("recipeYield")
    servings, servings_type = _servings(yield_raw if isinstance(yield_raw, str) else "")
    image = recipe.get("image")
    locale = _first_match(OG_LOCALE_PATTERNS, html)

    return RecipeRecord(
        source_id=source_id,
        name=name.strip(),
        ingredients=ingredients,
        servings=servings,
        servings_type=servings_type,
        prep_minutes=minutes_from_duration(_as_str(recipe.get("prepTime"))),
        total_minutes=minutes_from_duration(_as_str(recipe.get("totalTime"))),
        share_code=code,
        share_url=normalized,
        app_link=build_app_link(source_id),
        language=locale,
        image=image if isinstance(image, str) else None,
    )


def _as_str(value: Any) -> str | None:
    return value if isinstance(value, str) else None


async def async_fetch_recipe(session: aiohttp.ClientSession, url: str) -> RecipeRecord:
    """Fetch and parse a recipe share page."""
    normalized, _ = parse_share_url(url)
    timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
    try:
        async with session.get(normalized, timeout=timeout, allow_redirects=True) as response:
            if response.status != 200:
                raise RecipeFetchError(f"unexpected HTTP status {response.status}")
            if urlsplit(str(response.url)).hostname != SHARE_HOST:
                raise RecipeFetchError("redirect left the share host")
            body = bytearray()
            async for chunk in response.content.iter_chunked(64 * 1024):
                body.extend(chunk)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise RecipeFetchError("share page is too large")
    except aiohttp.ClientError as err:
        raise RecipeFetchError("could not fetch share page") from err
    except TimeoutError as err:
        raise RecipeFetchError("share page request timed out") from err

    if not body:
        raise RecipeFetchError("share page is empty")
    return parse_share_page(body.decode("utf-8", errors="replace"), normalized)
