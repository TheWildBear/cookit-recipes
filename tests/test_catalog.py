"""Tests for the public catalog client and catalog import service."""

from __future__ import annotations

import pytest
from custom_components.cookit_recipes import services as services_module
from custom_components.cookit_recipes.catalog import (
    CatalogFetchError,
    CatalogParseError,
    async_catalog_token,
    record_from_catalog_payload,
)
from custom_components.cookit_recipes.const import (
    DOMAIN,
    SERVICE_IMPORT_CATALOG_RECIPE,
    SERVICE_REFRESH_RECIPE,
)
from custom_components.cookit_recipes.models import RecipeRecord
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from tests.helpers import setup_entry

CATALOG_SOURCE_ID = "cecdb6ed-dcc2-4d3c-97ae-b5fb6375ebbb"
CATALOG_VARIANT_ID = "ba6fb1e7-2f57-40c1-a917-bdbb1df4ebbf"

DETAIL_PAYLOAD = {
    "locale": "de",
    "recipe": {
        "id": CATALOG_SOURCE_ID,
        "title": "Çiğ Köfte",
        "previewImage": "https://media3.bsh-group.com/Recipes/400x400/test.jpg",
        "keywords": ["kitchenmachinerecipe", "vegan"],
        "productTypes": ["KitchenMachine"],
        "variantIds": [CATALOG_VARIANT_ID],
        "type": "Recipe 2",
    },
    "variants": [
        {
            "id": CATALOG_VARIANT_ID,
            "summary": "Türkische Bulgur-Bällchen",
            "basics": {
                "servings": "1500 g",
                "preparationTime": 1800,
                "totalTime": 2820,
                "numberOfServings": 1500,
                "servingDetails": {"amount": 1500, "unit": "g"},
            },
            "nutritionalValues": {"nutritionUnit": "piece", "kcal": 180, "fat": 5},
            "ingredientLists": [
                {
                    "name": "Zutaten",
                    "ingredients": [
                        {
                            "amount": "500",
                            "unit": "weight",
                            "description": "Bulgur, fein",
                            "displayText": "500 g; Bulgur, fein",
                        },
                        {
                            "amount": "400",
                            "unit": "liquidVolume",
                            "description": "Wasser, kochend",
                            "displayText": "400 ml; Wasser, kochend",
                        },
                    ],
                }
            ],
            "steps": [
                {
                    "title": "Zubereiten",
                    "description": "Die Zutaten in die Schüssel geben und kurz umrühren.",
                    "settings": [{"displayText": "2 Min. | Stufe 3"}],
                },
                {
                    "title": "Ruhen lassen",
                    "description": "Ca. 10 Min. ziehen lassen.",
                    "settings": [],
                    "alternativeSetting": {"text": "Manuell: 10 Min."},
                },
            ],
        }
    ],
}


def test_record_from_catalog_payload() -> None:
    record = record_from_catalog_payload(DETAIL_PAYLOAD)
    assert record.source_id == CATALOG_SOURCE_ID
    assert record.name == "Çiğ Köfte"
    assert record.source == "catalog"
    assert record.share_url == ""
    assert record.image == "https://media3.bsh-group.com/Recipes/400x400/test.jpg"
    assert record.ingredients == ("500 g Bulgur, fein", "400 ml Wasser, kochend")
    assert record.servings == 1500
    assert record.servings_type == "g"
    assert record.prep_minutes == 30
    assert record.total_minutes == 47
    assert record.variants == {"cookit": CATALOG_VARIANT_ID}
    assert len(record.steps) == 2
    assert record.steps[0].title == "Zubereiten"
    assert record.steps[0].settings == ("2 Min. | Stufe 3",)
    assert record.steps[1].alternative == "Manuell: 10 Min."
    assert record.nutrition["kcal"] == 180


def test_record_from_catalog_payload_variant_and_errors() -> None:
    with pytest.raises(CatalogParseError):
        record_from_catalog_payload(DETAIL_PAYLOAD, "00000000-0000-0000-0000-000000000000")
    with pytest.raises(CatalogParseError):
        record_from_catalog_payload({"recipe": {"id": "nope", "title": "x"}, "variants": []})
    with pytest.raises(CatalogParseError):
        record_from_catalog_payload({"recipe": {"id": CATALOG_SOURCE_ID, "title": "x"}})


def test_record_serialization_roundtrip() -> None:
    record = record_from_catalog_payload(DETAIL_PAYLOAD)
    restored = RecipeRecord.from_dict(record.to_dict())
    assert restored.steps == record.steps
    assert restored.nutrition == record.nutrition
    assert restored.source == "catalog"
    legacy = record.to_dict()
    legacy.pop("steps")
    legacy.pop("nutrition")
    legacy.pop("source")
    old = RecipeRecord.from_dict(legacy)
    assert old.steps == ()
    assert old.nutrition == {}
    assert old.source == "share"


class FakeResponse:
    def __init__(self, status: int, payload: dict) -> None:
        self.status = status
        self._payload = payload

    async def json(self, content_type: str | None = None):
        return self._payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args) -> None:
        return None


class FakeSession:
    """Minimal aiohttp session stand-in for token requests."""

    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = responses
        self.posts: list[tuple[str, dict, dict]] = []

    def post(self, url: str, *, json: dict, headers: dict, timeout=None):
        self.posts.append((url, json, headers))
        return self.responses.pop(0)


class FakeConfig:
    language = "de"


class FakeHass:
    def __init__(self) -> None:
        self.data: dict = {}
        self.config = FakeConfig()


async def test_catalog_token_cached() -> None:
    hass = FakeHass()
    token_payload = {
        "data": {
            "hcId": "x",
            "tokenData": {"access_token": "tok-1", "expires_in": 3600},
        }
    }
    session = FakeSession([FakeResponse(200, token_payload)])
    token = await async_catalog_token(hass, session)  # type: ignore[arg-type]
    assert token == "tok-1"
    again = await async_catalog_token(hass, session)  # type: ignore[arg-type]
    assert again == "tok-1"
    assert len(session.posts) == 1
    url, body, headers = session.posts[0]
    assert url.endswith("/account/anonymous")
    assert body["instanceId"]
    assert headers["Content-Type"] == "application/vnd.bsh.hca.v1+json"


async def test_catalog_token_error() -> None:
    hass = FakeHass()
    session = FakeSession([FakeResponse(500, {})])
    with pytest.raises(CatalogFetchError):
        await async_catalog_token(hass, session)  # type: ignore[arg-type]


async def test_import_catalog_recipe_service(hass, monkeypatch) -> None:
    entry = await setup_entry(hass)

    async def fake_fetch(_hass, _session, source_id, variant_id=None):
        assert source_id == CATALOG_SOURCE_ID
        return record_from_catalog_payload(DETAIL_PAYLOAD, variant_id)

    monkeypatch.setattr(services_module, "async_fetch_catalog_recipe", fake_fetch)
    response = await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_CATALOG_RECIPE,
        {"source_id": CATALOG_SOURCE_ID},
        blocking=True,
        return_response=True,
    )
    assert response["source_id"] == CATALOG_SOURCE_ID
    assert response["created"] is True
    assert response["steps"] == 2
    assert response["variant_id"] == CATALOG_VARIANT_ID
    record = entry.runtime_data.store.recipes[CATALOG_SOURCE_ID]
    assert record.source == "catalog"
    assert record.variants == {"cookit": CATALOG_VARIANT_ID}

    async def fake_refresh(_hass, _session, source_id, variant_id=None):
        return record_from_catalog_payload(DETAIL_PAYLOAD)

    monkeypatch.setattr(services_module, "async_fetch_catalog_recipe", fake_refresh)
    refreshed = await hass.services.async_call(
        DOMAIN,
        SERVICE_REFRESH_RECIPE,
        {"source_id": CATALOG_SOURCE_ID},
        blocking=True,
        return_response=True,
    )
    assert refreshed["updated"] is True


async def test_import_catalog_recipe_errors(hass, monkeypatch) -> None:
    await setup_entry(hass)

    async def bad_fetch(*_args, **_kwargs):
        raise CatalogParseError("bad")

    monkeypatch.setattr(services_module, "async_fetch_catalog_recipe", bad_fetch)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_IMPORT_CATALOG_RECIPE,
            {"source_id": CATALOG_SOURCE_ID},
            blocking=True,
            return_response=True,
        )

    async def offline_fetch(*_args, **_kwargs):
        raise CatalogFetchError("offline")

    monkeypatch.setattr(services_module, "async_fetch_catalog_recipe", offline_fetch)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_IMPORT_CATALOG_RECIPE,
            {"source_id": CATALOG_SOURCE_ID},
            blocking=True,
            return_response=True,
        )
