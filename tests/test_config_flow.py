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

from tests.helpers import SHARE_URL, make_share_html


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
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_EXCLUDE_WATER: False}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_EXCLUDE_WATER: False}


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
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_EXCLUDE_WATER: True}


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
