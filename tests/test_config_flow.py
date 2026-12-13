"""Tests for the config, options and reconfigure flows."""

from __future__ import annotations

from custom_components.cookit_recipes.const import (
    CONF_EXCLUDE_WATER,
    CONF_INITIAL_URL,
    CONF_SHARE_URL,
    DOMAIN,
)
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from tests.helpers import (
    SECOND_SOURCE_ID,
    SECOND_URL,
    SHARE_URL,
    SOURCE_ID,
    make_share_html,
    setup_entry,
)


async def test_user_flow_empty(hass) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Cookit Recipes"
    assert result["data"] == {}
    assert result["options"] == {CONF_EXCLUDE_WATER: True}


async def test_user_flow_with_link(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SHARE_URL: SHARE_URL}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_INITIAL_URL: SHARE_URL}


async def test_user_flow_invalid_url(hass) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SHARE_URL: "https://example.com/foo/bar"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_url"}


async def test_user_flow_cannot_connect(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, status=500)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SHARE_URL: SHARE_URL}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_already_configured(hass) -> None:
    MockConfigEntry(domain=DOMAIN, data={}, entry_id="existing").add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow(hass) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_EXCLUDE_WATER: True},
        entry_id="options-test",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_EXCLUDE_WATER: False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_EXCLUDE_WATER] is False
    assert result["data"]["exclude_ingredients"] == []


async def test_reconfigure_flow(hass) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_EXCLUDE_WATER: True},
        entry_id="reconfigure-test",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": entry.entry_id,
        },
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EXCLUDE_WATER: False}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.options[CONF_EXCLUDE_WATER] is False


async def test_user_flow_parse_error(hass, aioclient_mock) -> None:
    aioclient_mock.get(SHARE_URL, text=make_share_html(include_recipe=False))
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SHARE_URL: SHARE_URL}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_unique_id_conflict(hass) -> None:
    MockConfigEntry(
        domain=DOMAIN,
        data={},
        unique_id=DOMAIN,
        entry_id="unique-id-test",
    ).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow_defaults(hass) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={},
        entry_id="options-defaults",
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_EXCLUDE_WATER] is True
    assert result["data"]["exclude_ingredients"] == []
    assert result["data"]["capture_enabled"] is False
    assert result["data"]["notify_enabled"] is False


async def test_reconfigure_keeps_entry_data(hass) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_INITIAL_URL: SHARE_URL},
        options={CONF_EXCLUDE_WATER: True},
        entry_id="reconfigure-data",
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": config_entries.SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EXCLUDE_WATER: False}
    )
    assert result["type"] is FlowResultType.ABORT
    assert entry.data[CONF_INITIAL_URL] == SHARE_URL
    assert entry.options[CONF_EXCLUDE_WATER] is False


async def test_options_add_recipe(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-add-recipe")
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipe"}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SHARE_URL: SHARE_URL}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "add_recipe_done"
    assert result["description_placeholders"]["name"] == "Champignons mit Knoblauchsauce"
    assert result["menu_options"] == ["add_recipe", "finish"]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(entry.runtime_data.data.recipes) == 1
    assert entry.options == {CONF_EXCLUDE_WATER: True}


async def test_options_add_recipe_next_link(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-add-two")
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    aioclient_mock.get(SECOND_URL, text=make_share_html(name="Biryani", source_id=SECOND_SOURCE_ID))
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipe"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SHARE_URL: SHARE_URL}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipe"}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SHARE_URL: SECOND_URL}
    )
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(entry.runtime_data.data.recipes) == 2


async def test_options_add_recipe_invalid_url(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-invalid")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipe"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SHARE_URL: "https://example.com/a/b"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_url"}


async def test_options_add_recipe_cannot_connect(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-cannot-connect")
    aioclient_mock.get(SHARE_URL, status=500)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipe"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SHARE_URL: SHARE_URL}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_options_add_recipe_not_loaded(hass, aioclient_mock) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_EXCLUDE_WATER: True},
        entry_id="options-not-loaded",
    )
    entry.add_to_hass(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipe"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SHARE_URL: SHARE_URL}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "not_loaded"}


from custom_components.cookit_recipes.const import (  # noqa: E402
    CONF_APPLIANCE,
    CONF_CAPTURE_ENABLED,
    CONF_EXCLUDE_INGREDIENTS,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_ON_IMPORT,
    CONF_NOTIFY_ON_UNKNOWN,
    CONF_NOTIFY_TARGETS,
    CONF_SOURCE_ENTITY,
    CONF_VARIANT_ENTITY,
    SERVICE_IMPORT_RECIPE,
)


async def _settings_form(hass, entry):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    return result


async def test_options_settings_extended(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-extended")
    hass.services.async_register("notify", "test", lambda call: None)
    result = await _settings_form(hass, entry)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_EXCLUDE_WATER: True,
            CONF_EXCLUDE_INGREDIENTS: "Salz, Pfeffer\nÖl",
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_quelle",
            CONF_VARIANT_ENTITY: "sensor.cookit_variante",
            CONF_APPLIANCE: "cookit2",
            CONF_NOTIFY_ENABLED: True,
            CONF_NOTIFY_TARGETS: ["notify.test"],
            CONF_NOTIFY_ON_IMPORT: True,
            CONF_NOTIFY_ON_UNKNOWN: False,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_EXCLUDE_INGREDIENTS] == ["Salz", "Pfeffer", "Öl"]
    assert result["data"][CONF_CAPTURE_ENABLED] is True
    assert result["data"][CONF_APPLIANCE] == "cookit2"
    assert result["data"][CONF_NOTIFY_TARGETS] == ["notify.test"]
    assert result["data"][CONF_NOTIFY_ON_UNKNOWN] is False


async def test_options_settings_capture_requires_entities(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-capture-error")
    result = await _settings_form(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_CAPTURE_ENABLED: True,
            CONF_SOURCE_ENTITY: "sensor.cookit_quelle",
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "capture_entities_required"}


async def test_options_settings_notify_requires_targets(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-notify-error")
    result = await _settings_form(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_NOTIFY_ENABLED: True, CONF_NOTIFY_TARGETS: []},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "notify_targets_required"}


async def test_options_notify_targets_scan(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-scan")
    hass.services.async_register("notify", "test", lambda call: None)
    hass.services.async_register("notify", "send_message", lambda call: None)
    result = await _settings_form(hass, entry)
    schema = result["data_schema"].schema
    field = next(
        value for key, value in schema.items() if key == CONF_NOTIFY_TARGETS
    )
    options = field.config["options"]
    assert "notify.test" in options
    assert "notify.send_message" not in options


async def test_options_batch_import(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-batch")
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    aioclient_mock.get(
        SECOND_URL, text=make_share_html(name="Biryani", source_id=SECOND_SOURCE_ID)
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipes"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"links": f"{SHARE_URL}\n{SECOND_URL}"}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "batch_done"
    assert result["description_placeholders"] == {
        "created": "2",
        "updated": "0",
        "errors": "0",
        "error_list": "\u2013",
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert len(entry.runtime_data.data.recipes) == 2


async def test_options_batch_with_errors(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-batch-errors")
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipes"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"links": "https://example.com/nope\n" + SHARE_URL},
    )
    assert result["type"] is FlowResultType.MENU
    assert result["description_placeholders"]["created"] == "1"
    assert result["description_placeholders"]["errors"] == "1"


async def test_options_batch_empty(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-batch-empty")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipes"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"links": "\n  \n"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "no_links"}


async def test_options_batch_not_loaded(hass, aioclient_mock) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_EXCLUDE_WATER: True},
        entry_id="options-batch-not-loaded",
    )
    entry.add_to_hass(hass)
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "add_recipes"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"links": SHARE_URL}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "not_loaded"}


async def test_options_remove_recipe(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-remove")
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "remove_recipe"}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Champignons mit Knoblauchsauce"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "remove_recipe_confirm"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm": False}
    )
    assert result["errors"] == {"base": "not_confirmed"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm": True}
    )
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "remove_done"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.runtime_data.data.recipes == {}


async def test_options_remove_no_recipes(hass) -> None:
    entry = await setup_entry(hass, entry_id="options-remove-empty")
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "remove_recipe"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_recipes"


async def test_options_remove_not_loaded(hass) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={CONF_EXCLUDE_WATER: True},
        entry_id="options-remove-not-loaded",
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "remove_recipe"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_loaded"


async def test_options_remove_unknown_after_selection(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-remove-race")
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "remove_recipe"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Champignons mit Knoblauchsauce"}
    )
    await entry.runtime_data.async_remove_recipe(SOURCE_ID)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm": True}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unknown_recipe"


async def test_options_remove_confirm_not_loaded(hass, aioclient_mock) -> None:
    entry = await setup_entry(hass, entry_id="options-remove-confirm-not-loaded")
    aioclient_mock.get(SHARE_URL, text=make_share_html())
    await hass.services.async_call(
        DOMAIN,
        SERVICE_IMPORT_RECIPE,
        {"url": SHARE_URL},
        blocking=True,
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "remove_recipe"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Champignons mit Knoblauchsauce"}
    )
    entry.runtime_data = None
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"confirm": True}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_loaded"
