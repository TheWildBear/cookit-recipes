"""Pytest fixtures for the Cookit Recipes tests."""

from __future__ import annotations

import pytest
from custom_components.cookit_recipes.const import CONF_EXCLUDE_WATER, DOMAIN
from pytest_homeassistant_custom_component.common import MockConfigEntry

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable loading the custom integration in every test."""
    yield


@pytest.fixture
def mock_entry() -> MockConfigEntry:
    """Return a config entry that is not added to hass yet."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Cookit Recipes",
        data={},
        options={CONF_EXCLUDE_WATER: True},
        entry_id="cookit-recipes-test",
    )
