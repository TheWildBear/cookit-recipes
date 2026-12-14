"""Tests for notifications, auto-capture, filtering and maintenance actions."""

from __future__ import annotations

from datetime import timedelta

import pytest
from custom_components.cookit_recipes.config_flow import _split_terms
from custom_components.cookit_recipes.const import (
    CONF_APPLIANCE,
    CONF_CAPTURE_DELAY,
    CONF_CAPTURE_ENABLED,
    CONF_EXCLUDE_INGREDIENTS,
    CONF_EXCLUDE_WATER,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_ON_IMPORT,
    CONF_NOTIFY_ON_UNKNOWN,
    CONF_NOTIFY_TARGETS,
    CONF_SOURCE_ENTITY,
    CONF_VARIANT_ENTITY,
    DOMAIN,
    SERVICE_GET_RECIPE,
    SERVICE_GET_SHOPPING_LIST,
    SERVICE_IMPORT_DATA,
    SERVICE_IMPORT_RECIPE,
    SERVICE_REFRESH_ALL,
    SERVICE_REFRESH_RECIPE,
    SERVICE_SET_VARIANT,
)
from custom_components.cookit_recipes.models import RecipeRecord
from custom_components.cookit_recipes.notifications import (
    async_notify_import,
    async_notify_unknown,
)
from custom_components.cookit_recipes.store import RecipeStore
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from tests.helpers import (
    SECOND_SOURCE_ID,
    SECOND_URL,
    SHARE_URL,
    SOURCE_ID,
    VARIANT_ID,
    make_share_html,
    setup_entry,
)

NOTIFY = "test_notify"


@pytest.fixture
def notify_calls(hass):
    calls: list[dict] = []

    async def _handler(call):
        calls.append(dict(call.data))

    hass.services.async_register("notify", NOTIFY, _handler)
    return calls


async def test_import_notification(hass, aioclient_mock, notify_calls) -> None:
    await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: [f"notify.{NOTIFY}"],
            CONF_NOTIFY_ON_IMPORT: True,
        },
    )
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert notify_calls
    assert "Champignons mit Knoblauchsauce" in notify_calls[0]["message"]


async def test_import_notification_disabled(hass, aioclient_mock, notify_calls) -> None:
    await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: [f"notify.{NOTIFY}"],
            CONF_NOTIFY_ON_IMPORT: False,
        },
    )
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert not notify_calls


async def test_notification_target_missing_is_logged(hass, aioclient_mock) -> None:
    await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: ["notify.does_not_exist"],
            CONF_NOTIFY_ON_IMPORT: True,
        },
    )
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    await hass.async_block_till_done()


async def test_exclude_ingredients(hass, aioclient_mock) -> None:
    await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_EXCLUDE_INGREDIENTS: ["Salz"],
        },
    )
    aioclient_mock.get(
        SHARE_URL,
        text=make_share_html(ingredients=["1 TL Salz", "1 TL Meersalz", "800 ml Wasser", "1 Ei"]),
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_SHOPPING_LIST,
        {"recipes": ["Champignons mit Knoblauchsauce"]},
        blocking=True,
        return_response=True,
    )
    assert result["ingredients"] == ["1 Ei"]
    assert "1 TL Salz" in result["excluded"]
    assert "1 TL Meersalz" in result["excluded"]
    assert "800 ml Wasser" in result["excluded"]


async def test_default_appliance(hass, aioclient_mock) -> None:
    await setup_entry(
        hass,
        options={CONF_EXCLUDE_WATER: True, CONF_APPLIANCE: "cookit2"},
    )
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_SET_VARIANT,
        {"source_id": SOURCE_ID, "variant_id": VARIANT_ID},
        blocking=True,
        return_response=True,
    )
    assert result["appliance"] == "cookit2"
    recipe = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_RECIPE,
        {"source_id": SOURCE_ID},
        blocking=True,
        return_response=True,
    )
    assert recipe["variants"] == {"cookit2": VARIANT_ID}


async def test_refresh_recipe_and_all(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    aioclient_mock.get(SECOND_URL, text=make_share_html(name="Biryani", source_id=SECOND_SOURCE_ID))
    await hass.services.async_call(DOMAIN, SERVICE_IMPORT_RECIPE, {"url": SHARE_URL}, blocking=True)
    await hass.services.async_call(
        DOMAIN, SERVICE_IMPORT_RECIPE, {"url": SECOND_URL}, blocking=True
    )

    one = await hass.services.async_call(
        DOMAIN,
        SERVICE_REFRESH_RECIPE,
        {"name": "Champignons mit Knoblauchsauce"},
        blocking=True,
        return_response=True,
    )
    assert one["updated"] is True

    all_result = await hass.services.async_call(
        DOMAIN,
        SERVICE_REFRESH_ALL,
        {},
        blocking=True,
        return_response=True,
    )
    assert all_result == {"updated": 2, "skipped": 0, "errors": []}
    assert len(entry.runtime_data.data.recipes) == 2


async def test_refresh_recipe_skips_legacy(hass) -> None:
    await setup_entry(hass)
    legacy = {
        "rezepte": {"Legacy": {"zutaten": ["1 Ei"]}},
        "links": {"Legacy": {"quelle": SOURCE_ID}},
        "ids": {"Legacy": {"quelle": SOURCE_ID, "variante": ""}},
    }
    await hass.services.async_call(DOMAIN, SERVICE_IMPORT_DATA, {"data": legacy}, blocking=True)
    result = await hass.services.async_call(
        DOMAIN,
        SERVICE_REFRESH_RECIPE,
        {"name": "Legacy"},
        blocking=True,
        return_response=True,
    )
    assert result["skipped"] is True
    all_result = await hass.services.async_call(
        DOMAIN, SERVICE_REFRESH_ALL, {}, blocking=True, return_response=True
    )
    assert all_result["skipped"] == 1


async def test_refresh_recipe_errors(hass, aioclient_mock) -> None:
    await setup_entry(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(DOMAIN, SERVICE_IMPORT_RECIPE, {"url": SHARE_URL}, blocking=True)

    aioclient_mock.clear_requests()
    aioclient_mock.get(SHARE_URL, status=500)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_REFRESH_RECIPE,
            {"name": "Champignons mit Knoblauchsauce"},
            blocking=True,
        )
    result = await hass.services.async_call(
        DOMAIN, SERVICE_REFRESH_ALL, {}, blocking=True, return_response=True
    )
    assert result["errors"] == ["Champignons mit Knoblauchsauce"]


async def test_refresh_recipe_invalid_stored_url(hass) -> None:
    entry = await setup_entry(hass)
    record = RecipeRecord(
        source_id=SOURCE_ID,
        name="Bad URL",
        ingredients=("1 Ei",),
        share_url="https://example.com/nope",
    )
    entry.runtime_data.store.upsert(record)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_REFRESH_RECIPE,
            {"source_id": SOURCE_ID},
            blocking=True,
        )


async def test_auto_capture_known(hass, aioclient_mock) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_source",
            CONF_VARIANT_ENTITY: "sensor.cookit_variant",
        },
    )
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(DOMAIN, SERVICE_IMPORT_RECIPE, {"url": SHARE_URL}, blocking=True)
    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    hass.states.async_set("sensor.cookit_variant", VARIANT_ID)
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()
    recipe = await hass.services.async_call(
        DOMAIN,
        SERVICE_GET_RECIPE,
        {"source_id": SOURCE_ID},
        blocking=True,
        return_response=True,
    )
    assert recipe["variants"] == {"cookit": VARIANT_ID}
    assert entry.runtime_data.data.last_detected is not None


async def test_auto_capture_unknown_notifies(hass, notify_calls) -> None:
    await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_source",
            CONF_VARIANT_ENTITY: "sensor.cookit_variant",
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: [f"notify.{NOTIFY}"],
            CONF_NOTIFY_ON_UNKNOWN: True,
        },
    )
    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    hass.states.async_set("sensor.cookit_variant", VARIANT_ID)
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()
    assert notify_calls
    assert "noch nicht in cookit_recipes" in notify_calls[0]["message"]


async def test_auto_capture_invalid_states(hass) -> None:
    await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_source",
            CONF_VARIANT_ENTITY: "sensor.cookit_variant",
        },
    )
    hass.states.async_set("sensor.cookit_source", "unknown")
    hass.states.async_set("sensor.cookit_variant", VARIANT_ID)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()
    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    hass.states.async_set("sensor.cookit_variant", "unavailable")
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()


async def test_split_terms_non_string() -> None:
    assert _split_terms(None) == []


async def test_options_remove_unknown_selection(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-remove-unknown")
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    aioclient_mock.get(SECOND_URL, text=make_share_html(name="Biryani", source_id=SECOND_SOURCE_ID))
    await hass.services.async_call(DOMAIN, SERVICE_IMPORT_RECIPE, {"url": SHARE_URL}, blocking=True)
    await hass.services.async_call(
        DOMAIN, SERVICE_IMPORT_RECIPE, {"url": SECOND_URL}, blocking=True
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "remove_recipe"}
    )
    await entry.runtime_data.async_remove_recipe(SOURCE_ID)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Champignons mit Knoblauchsauce"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "unknown_recipe"}


async def test_auto_capture_missing_entities(hass) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
        },
    )
    assert entry.runtime_data._capture_unsub is None


async def test_auto_capture_timer_cancel_and_invalid(hass) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_source",
            CONF_VARIANT_ENTITY: "sensor.cookit_variant",
            CONF_APPLIANCE: "cookit2",
        },
    )
    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    await hass.async_block_till_done()
    hass.states.async_set("sensor.cookit_source", "57247780-7e25-43d1-aff9-12674ea15c2d")
    await hass.async_block_till_done()
    assert entry.runtime_data._capture_timer is not None
    entry.runtime_data._capture_timer()  # cancel branch
    entry.runtime_data._capture_timer = None

    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    hass.states.async_set("sensor.cookit_variant", "unavailable")
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()


async def test_auto_capture_options_without_entities(hass) -> None:
    entry = await setup_entry(hass, options={CONF_EXCLUDE_WATER: True})
    entry.runtime_data.options[CONF_SOURCE_ENTITY] = None
    entry.runtime_data.options[CONF_VARIANT_ENTITY] = None
    await entry.runtime_data._async_capture(None)


async def test_notify_unknown_disabled(hass) -> None:
    await async_notify_unknown(hass, {}, SOURCE_ID, VARIANT_ID)
    await async_notify_unknown(
        hass,
        {CONF_NOTIFY_ENABLED: True, CONF_NOTIFY_ON_UNKNOWN: False},
        SOURCE_ID,
        VARIANT_ID,
    )


async def test_notify_invalid_targets(hass) -> None:
    record = RecipeRecord(source_id=SOURCE_ID, name="X", ingredients=("1 Ei",))
    await async_notify_import(
        hass,
        {CONF_NOTIFY_ENABLED: True, CONF_NOTIFY_TARGETS: "not-a-list"},
        record,
        created=True,
    )
    await async_notify_import(
        hass,
        {CONF_NOTIFY_ENABLED: True, CONF_NOTIFY_TARGETS: ["bad-target"]},
        record,
        created=True,
    )


async def test_refresh_selectors(hass) -> None:
    await setup_entry(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, SERVICE_REFRESH_RECIPE, {}, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_REFRESH_RECIPE,
            {"name": "Missing"},
            blocking=True,
        )


from custom_components.cookit_recipes.const import (  # noqa: E402
    MISSING_VARIANT_LIMIT,
    SERVICE_NOTIFY_MISSING_VARIANTS,
)
from custom_components.cookit_recipes.services import (  # noqa: E402
    async_notify_missing_variants_batch,
)


def _missing_record(index: int):
    source = f"00000000-0000-0000-0000-{index:012d}"
    return RecipeRecord(
        source_id=source,
        name=f"Missing {index:02d}",
        ingredients=("1 Ei",),
        app_link=f"https://qr.home-connect.com/?{source}",
    )


async def test_notify_missing_variants_batches(hass, notify_calls) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: [f"notify.{NOTIFY}"],
        },
    )
    for index in range(12):
        entry.runtime_data.store.upsert(_missing_record(index))
    await entry.runtime_data.async_save()

    first = await hass.services.async_call(
        DOMAIN, SERVICE_NOTIFY_MISSING_VARIANTS, {}, blocking=True, return_response=True
    )
    assert first["sent"] == MISSING_VARIANT_LIMIT
    assert first["missing_total"] == 12
    assert first["persistent"] is False
    assert len(notify_calls) == MISSING_VARIANT_LIMIT
    assert notify_calls[0]["clickAction"].startswith("https://qr.home-connect.com/?")
    assert notify_calls[0]["tag"].startswith("cookit-variante-")

    second = await hass.services.async_call(
        DOMAIN, SERVICE_NOTIFY_MISSING_VARIANTS, {}, blocking=True, return_response=True
    )
    assert second["sent"] == 2
    assert second["reminded_total"] == 12

    third = await hass.services.async_call(
        DOMAIN, SERVICE_NOTIFY_MISSING_VARIANTS, {}, blocking=True, return_response=True
    )
    assert third["sent"] == MISSING_VARIANT_LIMIT


async def test_notify_missing_variants_empty(hass) -> None:
    await setup_entry(hass)
    result = await hass.services.async_call(
        DOMAIN, SERVICE_NOTIFY_MISSING_VARIANTS, {}, blocking=True, return_response=True
    )
    assert result == {
        "sent": 0,
        "missing_total": 0,
        "reminded_total": 0,
        "persistent": False,
    }


async def test_notify_missing_variants_persistent_fallback(hass) -> None:
    hass.services.async_register("persistent_notification", "create", lambda call: None)
    entry = await setup_entry(hass, options={CONF_EXCLUDE_WATER: True})
    entry.runtime_data.store.upsert(_missing_record(1))
    result = await async_notify_missing_variants_batch(hass, entry, entry.runtime_data)
    assert result["persistent"] is True
    assert result["sent"] == 0


async def test_notify_missing_variants_invalid_target_fallback(hass) -> None:
    hass.services.async_register("persistent_notification", "create", lambda call: None)
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: ["notify.does_not_exist"],
        },
    )
    entry.runtime_data.store.upsert(_missing_record(1))
    result = await async_notify_missing_variants_batch(hass, entry, entry.runtime_data)
    assert result["persistent"] is True
    assert result["sent"] == 0


async def test_options_missing_variants(hass, notify_calls) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: [f"notify.{NOTIFY}"],
        },
        entry_id="options-missing-variants",
    )
    entry.runtime_data.store.upsert(_missing_record(1))
    await entry.runtime_data.async_save()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "missing_variants"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"]["count"] == "1"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm": False}
    )
    assert result["errors"] == {"base": "not_confirmed"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"confirm": True})
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "missing_done"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert notify_calls


async def test_options_missing_variants_none(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-missing-none")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "missing_variants"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_missing_variants"


async def test_options_missing_variants_not_loaded(hass) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_EXCLUDE_WATER: True},
        entry_id="options-missing-not-loaded",
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "missing_variants"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_loaded"


async def test_recipe_reminder_timestamp_roundtrip(hass) -> None:
    record = RecipeRecord(
        source_id=SOURCE_ID,
        name="X",
        ingredients=("1 Ei",),
        variant_reminder_at="2026-12-14T10:00:00+00:00",
    )
    assert RecipeRecord.from_dict(record.to_dict()).variant_reminder_at
    store = RecipeStore(hass)
    await store.async_load()
    store.upsert(record)
    updated = RecipeRecord(source_id=SOURCE_ID, name="Y", ingredients=("1 Ei",))
    store.upsert(updated)
    assert store.recipes[SOURCE_ID].variant_reminder_at == "2026-12-14T10:00:00+00:00"


async def test_auto_capture_unknown_without_notify(hass) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_source",
            CONF_VARIANT_ENTITY: "sensor.cookit_variant",
            CONF_NOTIFY_ENABLED: False,
        },
    )
    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    hass.states.async_set("sensor.cookit_variant", VARIANT_ID)
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()
    assert entry.runtime_data.data.last_detected is not None


async def test_auto_capture_unknown_invalid_target(hass) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_source",
            CONF_VARIANT_ENTITY: "sensor.cookit_variant",
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: ["notify.does_not_exist"],
            CONF_NOTIFY_ON_UNKNOWN: True,
        },
    )
    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    hass.states.async_set("sensor.cookit_variant", VARIANT_ID)
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()
    assert entry.runtime_data.data.last_detected is not None


async def test_auto_capture_invalid_delay(hass) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_source",
            CONF_VARIANT_ENTITY: "sensor.cookit_variant",
            CONF_CAPTURE_DELAY: "invalid",
        },
    )
    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    await hass.async_block_till_done()
    assert entry.runtime_data._capture_timer is not None


async def test_auto_capture_marks_cooked(hass, aioclient_mock) -> None:
    entry = await setup_entry(
        hass,
        options={
            CONF_EXCLUDE_WATER: True,
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_source",
            CONF_VARIANT_ENTITY: "sensor.cookit_variant",
        },
    )
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(DOMAIN, SERVICE_IMPORT_RECIPE, {"url": SHARE_URL}, blocking=True)
    hass.states.async_set("sensor.cookit_source", SOURCE_ID)
    hass.states.async_set("sensor.cookit_variant", VARIANT_ID)
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=6))
    await hass.async_block_till_done()
    assert entry.runtime_data.store.recipes[SOURCE_ID].cook_count == 1
